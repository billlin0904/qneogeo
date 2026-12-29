import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from dataclasses import replace

from fight_review import Point, estimate, display, find_drops, load, missed, report, rows
from rate_strip import History
from turning_points import analyse
from guard_audit import read_blocks,blocked


def fixture(*values):
    return [Point('iori','大門',1,i,0,'',99,63,0,0,'','0','31',p,p,False) for i,p in enumerate(values,1)]


class ReviewTests(unittest.TestCase):
    def test_whole_arc_includes_the_stall_before_the_initial_hit(self):
        seq=[replace(p,hp=43,foe=104 if i<200 else 95 if i<380 else 0,
                     terminal=i==380,act=209 if i==200 else 123)
             for i,p in enumerate(fixture(*([.135]*200+[.17]*180+[.787])))]
        arc=analyse(seq,['大門','八神'])['arc']
        self.assertEqual([s['f'] for s in arc['steps']],[52,201,381,381])
        self.assertEqual(arc['cue']['f'],52)
        self.assertEqual(arc['after']['rate'],78.7)
        self.assertEqual([s['label'] for s in arc['beats']],['頭上揮擊','跳 D'])

    def test_last_low_not_false_start_and_p2_comeback(self):
        seq=fixture(.5,.6,.55,.6,.48)
        seq=[replace(p,hp=h,foe=b,terminal=i==4) for i,(p,h,b) in enumerate(zip(seq,[99,99,94,94,80],[99,89,89,84,84]))]
        g=analyse(seq,['八神','大門'])
        self.assertEqual(g['arc']['side'],'大門')
        self.assertEqual(g['arc']['cue']['f'],4)
        self.assertEqual(g['arc']['steps'][1]['f'],5)

    def test_guard_contact_not_idle_or_chip(self):
        self.assertFalse(blocked(30,0,255,255))
        self.assertFalse(blocked(30,1,10,10))
        self.assertFalse(blocked(30,0,0,10))
        self.assertTrue(blocked(30,0,10,10))
        seq=[replace(p,video=100+i,hp=h,foe=42,act=act,terminal=i==4)
             for i,(p,h,act) in enumerate(zip(fixture(.59,.59,.48,.44,.44),[54,54,40,34,34],[169,0,98,263,263]))]
        b=[dict(video=100,frame=1,decision=101,action='poke')]
        result=analyse(seq,['神樂','東丈'],blocks=b)
        self.assertEqual(result['events'][0]['route'],'玉響被擋 → 近 C → 掉 20 HP')
        self.assertTrue(result['events'][0]['flip'])
        seq[2]=replace(seq[2],act=36)
        self.assertFalse(analyse(seq,['神樂','東丈'],blocks=b)['losses'])
        seq[2]=replace(seq[2],act=98,foe=40)
        self.assertFalse(analyse(seq,['神樂','東丈'],blocks=b)['losses'])

    def test_contact_sidecar(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            (p/'frames.csv').write_text('round,frame,round_frame,opp_hp,opp_act,combo,new_decision,action\n1,3,1,40,30,0,0,reflect\n1,4,2,40,30,0,1,poke\n')
            self.assertFalse(read_blocks(p))
            (p/'contacts.csv').write_text('frame,stop,opp_stop\n3,10,10\n')
            self.assertEqual(read_blocks(p)[1][0]['decision'],4)

    def test_lead_changes_ignore_ties(self):
        seq=fixture(.50,.40,.50,.40,.60,.45,.60,.50,.60)
        seq=[replace(p,hp=round(p.raw*100),foe=50,terminal=i==8) for i,p in enumerate(seq)]
        g=analyse(seq,['八神','大門'])
        self.assertEqual(g['count'],3)
        self.assertEqual(g['winner'],'八神')
        self.assertEqual(g['key']['mark']['f'],7)
        self.assertEqual(g['deficit'],10)
        self.assertEqual(g['finish'],'時間到')

    def test_unfinished_draw_or_one_sided(self):
        seq=[replace(p,hp=63) for p in fixture(.5,.5,.48)]
        self.assertIsNone(analyse(seq,['八神','大門']))
        seq[-1]=replace(seq[-1],hp=63,terminal=True)
        self.assertIsNone(analyse(seq,['八神','大門']))
        seq[-1]=replace(seq[-1],hp=62,shown=0)
        g=analyse(seq,['八神','大門'])
        self.assertEqual((g['count'],g['deficit'],g['winner'],g['change']),(0,0,'大門',2))

    def test_actual_hp_and_winner_swing_after_deficit(self):
        seq=fixture(.5,.95,.05,.40,.45)
        seq=[replace(p,hp=h,foe=b,terminal=i==4) for i,(p,h,b) in enumerate(zip(seq,[99,99,4,4,4],[99,50,50,2,0]))]
        g=analyse(seq,['八神','大門'])
        self.assertEqual(g['change'],40)
        self.assertEqual(g['key']['mark']['f'],4)
        self.assertEqual(g['finish'],'KO')
        self.assertEqual(g['final']['mark']['f'],5)

    def test_same_probability_as_daimon(self):
        self.assertEqual(estimate(50,50),.5)
        self.assertAlmostEqual(estimate(63,104),.223082,places=5)
        for i in range(105):
            self.assertAlmostEqual(estimate(72,i)+estimate(i,72),1)
        self.assertEqual(display(.3,30,80,True),0)
        self.assertEqual(display(.8,50,5,True),1)
        self.assertEqual(display(.5,10,10,True),.5)

    def test_no_artificial_ko_or_timeout(self):
        seq=fixture(.5,.48,.46)
        seq[-1]=replace(seq[-1],terminal=True,shown=0.)
        self.assertEqual(find_drops(seq),[])
        self.assertEqual(find_drops(fixture(.9,.5,.2))[0][1:],(0,2))

    def test_rolling_window_and_multiple_hits(self):
        seq=fixture(.65,.65,.57,.44,.44,.75,.60)
        ev=find_drops(seq)
        self.assertEqual([(i,j) for _,i,j in ev],[(1,3),(5,6)])
        self.assertEqual(find_drops(fixture(.70,.64,.58),1),[])
        self.assertEqual(len(find_drops(fixture(.70,.64,.58),2)),1)

    def test_separate_rounds_and_no_missing_frames(self):
        seq=fixture(.85,.50)
        with self.assertRaises(ValueError):
            find_drops([seq[0],replace(seq[1],game=2)])
        with self.assertRaises(ValueError):
            find_drops([seq[0],replace(seq[1],f=3)])
        t=History()
        t.update(1,104,40)
        t.update(2,20,40,True)
        self.assertEqual(t.value,0)
        self.assertGreater(t.change[0],10)
        t.update(1,104,104)
        self.assertEqual(t.change,[0,0])
        self.assertEqual(t.value,.5)

    def test_only_unanswered_kick(self):
        seq=fixture(*([.6]*80))
        seq[0]=replace(seq[0],foe=68)
        seq[1]=replace(seq[1],act=183)
        seq[19]=replace(seq[19],act=184)
        self.assertEqual(len(list(missed(seq))),1)
        seq[21]=replace(seq[21],pad='2')
        self.assertFalse(list(missed(seq)))
        seq[21]=replace(seq[21],pad='0',foe=55)
        self.assertFalse(list(missed(seq)))

    def test_dual_pts_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            (p/'frames.csv').write_text('round,frame,daimon_hp,iori_hp,daimon_act,iori_act,rule,daimon_action\n2,1,104,104,0,0,,walk\n2,2,104,84,123,268,,jump\n')
            (p/'results.json').write_text(json.dumps([dict(game=2,video_first=4,frames=2)]))
            with patch('fight_review.times',return_value=[0,.1,.2,.3,.45]):
                target=report(p,movie=p/'sample.mp4')
                events=list(rows(target/'drops.csv'))
                self.assertEqual(len(events),1)
                self.assertEqual(events[0]['role'],'iori')
                self.assertEqual(events[0]['time'],'00:00.450')
                self.assertEqual(events[0]['first_video'],'5')
                with self.assertRaises(FileExistsError):
                    report(p,movie=p/'sample.mp4')

    def test_human_daimon_results(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            (p/'results.json').write_text('[[1,2,11,23,1]]')
            (p/'round-01.csv').write_text('frame,daimon_hp,kyo_hp,daimon_act,kyo_act\n1,23,12,0,0\n2,23,11,0,0\n')
            entries,video=load(p)
            self.assertEqual(entries['daimon',1][-1].shown,1)
            self.assertIsNone(video)

    def test_human_iori_contact_probability(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            for i in [1,2]:
                (p/f'match_{i}.csv').write_text('series,round,frame,iori_hp,kyo_hp,iori_act,kyo_act,base_win_prob\n'+f'{i},1,0,50,50,0,0,0.61\n')
            entries,_=load(p,series='1')
            self.assertEqual(entries['iori',1][0].raw,.61)
            self.assertEqual(len(entries['iori',1]),1)
