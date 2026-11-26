/*
 * 依第 7 局的逐幀追蹤，將 KOF98 MVS 攻擊方在地面命中後的取消流程轉寫成 C。
 * 欄位旁的 +0x 位移以 68000 的角色物件起點為準。
 * 此結構存放解讀後的欄位。讀取模擬器 RAM 時，請依各欄位位移取值。
 */
#include <stdbool.h>
#include <stdint.h>

typedef enum {
    WAIT_FOR_FIRST_CHECK,     /* $01B37A，等待第一次檢查取消指令。 */
    CHECK_CANCEL_COMMAND,    /* $01B388，逐幀檢查取消指令。 */
    WAIT_TO_DISPATCH         /* $01B3A2，指令已受理，等待命中停頓結束。 */
} CancelPhase;

typedef struct {
    uint8_t animation_flags; /* +0x7D，第 2、3 位決定允許的指令類別。 */
    uint8_t mode_flags;      /* +0x170，最高位可在特定條件下禁止類別 2。 */
    uint8_t hitstop;         /* +0x124，命中停頓倒數。扣 1 後檢查最高位。 */
    uint8_t cancel_queued;   /* +0x125，記錄這條路徑是否已受理取消指令。 */
    uint8_t first_check_in;  /* +0x128，距離第一次檢查取消指令的倒數。 */
    uint32_t candidate_pc;   /* +0x198，辨識函式選出的候選招式位址。 */
    CancelPhase phase;
} AttackerCancel;

typedef struct {
    bool matched;            /* 角色辨識函式回傳時，68000 的 Z 旗標為 0。 */
    uint8_t command_class;   /* 回傳值存於 D0 的低位元組，表示指令類別。 */
} CommandMatch;

typedef CommandMatch (*RecognizeCommand)(AttackerCancel *actor);
typedef void (*AcknowledgeCommand)(AttackerCancel *actor);

typedef enum {
    STILL_IN_HITSTOP,
    RESUME_ORIGINAL_MOVE,
    DISPATCH_QUEUED_MOVE
} CancelTickKind;

typedef struct {
    CancelTickKind kind;
    uint32_t target_pc;      /* 回傳 DISPATCH_QUEUED_MOVE 時，這是接招入口。 */
} CancelTick;

void begin_hit_cancel_path(AttackerCancel *actor, uint8_t hitstop)
{
    actor->hitstop = hitstop;             /* $01B35A，載入命中停頓時間。 */
    actor->cancel_queued = 0;             /* $01B360，清除已受理的指令狀態。 */
    actor->first_check_in = 3;            /* $01B36E，設定第一次檢查前的倒數。 */
    actor->phase = WAIT_FOR_FIRST_CHECK; /* $01B374，切換到等待檢查的處理器。 */
    /* 命中當幀立即更新一次，所以倒數同幀就從 3 減到 2。 */
}

static bool cancel_command_matches(AttackerCancel *actor,
                                   RecognizeCommand recognize)
{
    uint8_t gate = actor->animation_flags & 0x0Cu; /* $024BB2–$024BBA，確認目前招式允許哪些取消類別。 */
    if (gate == 0u || (gate == 8u && (actor->mode_flags & 0x80u) != 0u)) {
        return false;
    }

    /* $024BD6，呼叫角色專用的辨識函式。它可能先寫入候選位址 +0x198。 */
    CommandMatch command = recognize(actor);
    if (!command.matched) {
        return false;
    }

    gate = actor->animation_flags & 0x0Cu;         /* $024BDC，辨識回傳後重新讀取允許的類別。 */
    return gate == 12u || command.command_class == (uint8_t)(gate >> 2);
}

CancelTick tick_hit_cancel_path(AttackerCancel *actor,
                                RecognizeCommand recognize,
                                AcknowledgeCommand acknowledge)
{
    if (actor->phase == WAIT_FOR_FIRST_CHECK) {
        --actor->first_check_in;                      /* $01B37A，每幀扣 1。 */
        if (actor->first_check_in == 0u) {
            actor->phase = CHECK_CANCEL_COMMAND;      /* $01B382，倒數歸零的當幀就開始檢查。 */
        }
    }

    if (actor->phase == CHECK_CANCEL_COMMAND &&
        cancel_command_matches(actor, recognize)) {   /* $01B388，每幀檢查，直到受理指令或停頓結束。 */
        acknowledge(actor);                           /* $024BF4 → $01A4C6，確認並處理這筆指令。 */
        actor->cancel_queued = 1;                     /* $01B398，記住指令已受理，等停頓結束才出招。 */
        actor->phase = WAIT_TO_DISPATCH;
    }

    --actor->hitstop;                                  /* $01B3AA，每幀扣停頓倒數，當幀先查指令再扣。 */
    if ((actor->hitstop & 0x80u) == 0u) {              /* $01B3AE，BPL 在結果為 0 時也會繼續等待。 */
        return (CancelTick) { STILL_IN_HITSTOP, 0u };
    }
    if (actor->cancel_queued != 0u) {
        return (CancelTick) { DISPATCH_QUEUED_MOVE, actor->candidate_pc };
                                                     /* $01B3D0，停頓結束後跳到已受理的招式。 */
    }
    return (CancelTick) { RESUME_ORIGINAL_MOVE, 0u };  /* $01B3D2，沒有已受理的指令就繼續原招式。 */
}
