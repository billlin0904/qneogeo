/*
 * KOF98 MVS 第 7 局收招路徑的 C 轉寫。
 * 位移以 68000 匯流排為準，名稱對應實際觀察到的行為。
 * 這裡重現追蹤過的分支與欄位寫入。移動、碰撞、輸入取樣與動畫腳本由遊戲處理。
 */
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint8_t handler_be[4];              /* +0x00  68000 處理器位址。 */
    uint8_t other_04_to_79[0x7a - 4];
    uint8_t animation_ticks;           /* +0x7A  目前動畫腳本記錄的倒數。 */
    uint8_t other_7b;
    uint8_t animation_flags;           /* +0x7C  本次招式用 bit 7 通知結束。 */
} Actor68k;

_Static_assert(offsetof(Actor68k, animation_ticks) == 0x7a, "timer offset");
_Static_assert(offsetof(Actor68k, animation_flags) == 0x7c, "flag offset");

enum {
    MOVE_END_FLAG = 0x80,
    CONTINUE_MOVE_PC = 0x0491d0,
    EXIT_MOVE_PC = 0x025182,
    NORMAL_INPUT_ENTRY = 0x013aa2
};

static void write_handler_be(Actor68k *actor, uint32_t pc)
{
    actor->handler_be[0] = (uint8_t)(pc >> 24);
    actor->handler_be[1] = (uint8_t)(pc >> 16);
    actor->handler_be[2] = (uint8_t)(pc >> 8);
    actor->handler_be[3] = (uint8_t)pc;
}

void mark_script_end_005cb8(Actor68k *actor)
{
    /* 腳本命令 $005CB4 之後執行 ORI.B #$80,$7C(A4)。 */
    actor->animation_flags |= MOVE_END_FLAG;
}

uint32_t robert_next_pc_04acf4(const Actor68k *actor)
{
    /* $04ACF4 TST.B $7C(A4)
       $04ACF8 BPL   $0491D0
       $04ACFC JMP   $025182 */
    if ((actor->animation_flags & MOVE_END_FLAG) == 0u) {
        return CONTINUE_MOVE_PC;
    }
    return EXIT_MOVE_PC;
}

uint32_t exit_move_dispatch_025188(Actor68k *actor)
{
    /* $025182 先呼叫清理函式，接著切到處理一般動作的入口。 */
    write_handler_be(actor, NORMAL_INPUT_ENTRY);
    return NORMAL_INPUT_ENTRY;          /* $025190 JMP (A0) */
}

typedef enum {
    OUTSIDE_VERIFIED_HIT_WINDOWS,
    CLEAN_CROUCH_B_HIT,
    CROUCH_B_TRADE,
    OTHER_DOWN_B_PATH_HIT
} Replay7CrouchBResult;

Replay7CrouchBResult replay7_down_b_input_result(unsigned input_frame)
{
    /* 幀號從零開始，輸入對應快照的下一幀。 */
    if (input_frame >= 2770u && input_frame <= 2777u) {
        return CLEAN_CROUCH_B_HIT;
    }
    if (input_frame == 2778u) {
        return CROUCH_B_TRADE;
    }
    if (input_frame >= 2786u && input_frame <= 2791u) {
        /* 同樣的輸入在這個狀態走 $0158A6。 */
        return OTHER_DOWN_B_PATH_HIT;
    }
    return OUTSIDE_VERIFIED_HIT_WINDOWS;
}
