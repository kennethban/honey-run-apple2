; HONEY RUN - src/rules.s: flowers, the hive, flytraps, score, daylight
; (part of the program; assembled through src/bee.s)

; ============================================================
;  RULES: what is the bee over?  Flower, hive or flytrap.
;
;  Tile ids are grouped (see gen_equ.s), so the kind of tile is
;  found with a few compares:
;     below T_BLOSSOM          scenery, nothing happens
;     T_BLOSSOM .. T_TRAP-1    an open flower
;     T_TRAP .. T_HIVE-1       a flytrap: deadly
;     T_HIVE .. T_SOLID-1      the hive
;     T_SOLID and up           tree: never reached, bee cannot enter
;  colltmr counts frames spent over the same kind of thing, so
;  nectar moves one unit every few frames, not all at once.
; Scratch: A X Y, ptr, gptr, sptr, dptr, tcol, tline, tmp..tmp+4, tmp+6
; ============================================================
check_cell:
        clc
        lda bxl
        adc #7
        sta tmp
        lda bxh
        adc #0
        sta tmp+1
        lda by
        clc
        adc #5
        jsr tile_at
        cmp #T_BLOSSOM
        bcc cc_none
        cmp #T_TRAP
        bcc cc_blossom
        cmp #T_HIVE
        bcc cc_trap
        cmp #T_SOLID
        bcc cc_hive
cc_none:
        lda #3
        sta colltmr
        rts
cc_trap:
        lda #1
        sta dead
cc_r:   rts

; ---- over a flower: take one unit every 5th frame
; The kind of blossom shows how much nectar it holds, so the flower
; is redrawn one kind poorer after every unit and as a bud at the end.
; The map only says "blossom"; which flower it is, is found by
; looking for one whose top-left tile is within the 2 x 2 block.
cc_blossom:
        lda load
        cmp #CAP
        bcs cc_r
        inc colltmr             ; one unit of nectar every few frames
        lda colltmr
        cmp #5
        bcc cc_r
        lda #0
        sta colltmr
        ldx FNUM
cc_f:   dex
        bmi cc_r
        lda tcw
        sec
        sbc FCOL,x
        cmp #2
        bcs cc_f
        lda trow
        sec
        sbc FROW,x
        cmp #2
        bcs cc_f
        lda FNEC,x
        beq cc_r
        dec FNEC,x
        stx fidx
        inc load
        lda #$10                ; 10 points for gathering
        jsr add_score
        ldx load                ; one more cell of the meter is full
        dex
        lda #C_FULL
        jsr load_cell
        lda #$28
        ldx #$30
        jsr tone
        ldx fidx                ; redraw the flower as the kind that holds
        lda FCOL,x              ; what is left (blue 4, orange 3, violet 2,
        sta scolw               ; white 1), so every unit taken shows
        lda FROW,x
        sta srow
        lda FNEC,x
        beq cc_bud
        sec
        sbc #1
        asl                     ; 8 tile ids per kind of blossom
        asl
        asl
        clc
        adc #T_BLOSSOM
        bne cc_st
cc_bud: lda #T_BUD              ; empty: it closes into a bud
cc_st:  sta stile
        lda #2
        sta stw
        sta sth
        jmp stamp

; ---- over the hive: bank one unit every 4th frame
cc_hive:
        lda load
        beq cc_h1
        inc colltmr
        lda colltmr
        cmp #4
        bcc cc_h1
        lda #0
        sta colltmr
        dec load
        inc hive
        lda #$20                ; 20 more for bringing it home
        jsr add_score
        ldx load                ; one cell of the meter empties
        lda #C_EMPTY
        jsr load_cell
        jsr draw_hivecnt
        lda #$40
        ldx #$20
        jsr tone
        lda #$20
        ldx #$40
        jsr tone
        lda hive
        cmp quota
        bcc cc_h1
        lda #1
        sta daydone
cc_h1:  rts

; ---- add A (BCD) to the score and show it
; Scratch: A X Y, gptr, sptr, dptr, tcol, tline, tmp
add_score:
        sed
        clc
        adc score
        sta score
        bcc as_lo
        lda score+1             ; carried into the hundreds: redraw it all
        adc #0
        sta score+1
        lda score+2
        adc #0
        sta score+2
        cld
        jmp draw_score
as_lo:  cld                     ; usually only the last two digits change
        lda demo
        bne as_r
        lda #11
        sta tcol
        lda #0
        sta tline
        lda score
        jmp putbcd
as_r:   rts

; ---- what the skill setting changes: easy, normal, hard
sk_lives: .byte 4,3,3
sk_quota: .byte 8,12,16
sk_sun: .byte 10,8,6          ; frames per step of the sun

; ---- the sun goes down one step every sk_sun frames; at 0 the
;      bee is lost.  The meter is redrawn when it loses a cell.
; Scratch: A X Y, gptr, sptr, dptr, tcol, tline, tmp
tick_sun:
        inc suntick
        ldx skill
        lda suntick
        cmp sk_sun,x
        bcc ts_r
        lda #0
        sta suntick
        dec sun
        bne ts_1
        lda #1
        sta dead
        jmp draw_sun
ts_1:   lda sun
        and #31
        cmp #31
        bne ts_r
        jmp draw_sun
ts_r:   rts
