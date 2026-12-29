"""Back-roll catch only. Choose 6A at impact, before the next input."""
from iori_oki_h_candidates import DirectRekka
from iori_confirmed_rekka import CloseCRekka

class SpacedRekka(DirectRekka):
    def observe(self,frame,attack_frame,kind,before,after,ram):
        first=self.origin is None
        super().observe(frame,attack_frame,kind,before,after,ram)
        p,q=after
        if (first and self.origin is not None and p.animation==98 and 0<q.hp<before[1].hp
                and abs(p.x-q.x)<=47):
            for attr in ('animations','forward_a_edge','hits_before_rekka','rekka_edges'):
                setattr(self,attr,getattr(CloseCRekka,attr))
