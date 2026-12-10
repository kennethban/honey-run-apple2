; HONEY RUN - src/title.s: the title page and all strings
; (part of the program; assembled through src/bee.s)

; ============================================================
;  TITLE PAGE
;  Draws a strip of meadow with the game's own renderer, the big
;  lettering and the instructions, then plays the title tune
;  while watching the keyboard:  1 2 3 set the skill, K or J start
;  a game.  After two rounds of the tune it returns with demo = 1.
;  Also checks whether this machine can report a held key (akd).
; Scratch: A X Y, ptr, gptr, sptr, dptr, mptr, tcol, tline, tmp..tmp+5
; ============================================================
title_screen:
        jsr clear_all
        jsr clear_occ
        bit TXTCLR
        bit MIXCLR
        bit HIRES
        lda #0
        sta demo
        sta dtimer
        sta dtimer+1
        sta dhome
        sta scroll
        sta scroll7
        sta scroll7+1
        sta scrpx
        sta scrpx+1
        sta phase
        sta bxh
        sta bdir
        sta THN
        sta THN+1
        ldx #NENT-1
tt_e:   sta ETYPE,x
        dex
        bpl tt_e
        sta level
        lda #1
        sta day
        jsr gen_world           ; a meadow for the bottom of the page:
        lda #>MAP               ; keep only the bottom map rows ...
        sta ptr+1
        lda #0
        sta ptr
        tay
tt_c:   sta (ptr),y
        iny
        bne tt_c
        inc ptr+1
        ldx ptr+1
        cpx #(MAP>>8)+TITLEROWS
        bne tt_c
tt_t:   ldy #8                  ; ... and no trees, except the hive's stump
tt_t1:  lda (ptr),y
        cmp #T_SOLID
        bcc tt_t2
        lda #0
        sta (ptr),y
tt_t2:  iny
        cpy #48
        bne tt_t1
        inc ptr+1
        lda ptr+1
        cmp #(MAP>>8)+ROWS
        bne tt_t
        lda #66
        sta bxl
        lda #118
        sta by
        jsr draw_ground
        jsr row_count
        lda #0
        jsr set_page
        jsr render              ; draws page 1 and shows it
        lda #<logo              ; big lettering
        sta gptr
        lda #>logo
        sta gptr+1
        ldx #0
tt_lg:  clc
        lda hgrlo+4,x
        adc #6
        sta sptr
        lda hgrhi+4,x
        adc #0
        sta sptr+1
        ldy #LOGOW-1
tt_lg1: lda (gptr),y
        sta (sptr),y
        dey
        bpl tt_lg1
        clc
        lda gptr
        adc #LOGOW
        sta gptr
        bcc tt_lg2
        inc gptr+1
tt_lg2: inx
        cpx #LOGOH
        bne tt_lg
        lda #0
        sta ti
tt_p:   ldx ti
        lda ttab_lo,x
        sta ptr
        lda ttab_hi,x
        sta ptr+1
        jsr print
        inc ti
        lda ti
        cmp #NTITLE
        bne tt_p
        jsr show_skill
        lda #2                  ; the tune plays twice, then the demo
        sta ti
        lda #1
        sta tstate
tt_m:   lda #<tune_title
        sta tuneptr
        lda #>tune_title
        sta tuneptr+1
tt_k:   jsr tune_step
        bcc tt_k1
        dec ti
        bne tt_m
        lda #1                  ; nobody there: show how it is played
        sta demo
        lda #0
        sta tstate
        sta joymode
        sta akd
        beq tt_sd
tt_k1:  inc seed                ; time until a key is pressed seeds the RNG
        bne tt_k2
        inc seed+1
tt_k2:  lda KBD
        bpl tt_k
        bit KBDSTRB
        and #$7F
        sec
        sbc #'1'                ; 1, 2, 3 choose the skill
        cmp #3
        bcs tt_k3
        sta skill
        jsr show_skill
        lda #2
        sta ti
        bne tt_k
tt_k3:  adc #'1'-1              ; (carry set) the key again
        and #$5F
        cmp #'J'
        beq tt_joy
        cmp #'K'
        bne tt_k
        lda #0
        beq tt_go
tt_joy: lda #1
tt_go:  sta joymode
        lda #0
        sta tstate
        ldx #0                  ; can this machine tell that the key is
        ldy #200                ; still down?  (Apple IIe and later: bit 7
tt_a:   lda KBDSTRB             ; of $C010.  A II+ reads noise there.)
        bpl tt_a1
        lda #20
tt_a0:  sec
        sbc #1
        bne tt_a0
        dey
        bne tt_a
        inx
        ldy #0                  ; if so, how long it stays down stirs the
tt_a2:  inc seed                ; RNG some more
        bne tt_a3
        inc seed+1
tt_a3:  lda KBDSTRB
        bpl tt_a1
        dey
        bne tt_a2
tt_a1:  stx akd
tt_sd:  lda seed                ; the generator must never hold zero
        ora seed+1
        bne tt_r
        inc seed
tt_r:   rts

; ---- show the name of the current skill setting
; Scratch: A X Y, ptr, gptr, sptr, dptr, tcol, tline, tmp
show_skill:
        ldx skill
        lda sktab_lo,x
        sta ptr
        lda sktab_hi,x
        sta ptr+1
        jmp print
sktab_lo: .byte <sk0,<sk1,<sk2
sktab_hi: .byte >sk0,>sk1,>sk2
sk0:    .byte 28,82
        .scr "EASY  "
        .byte $FF
sk1:    .byte 28,82
        .scr "NORMAL"
        .byte $FF
sk2:    .byte 28,82
        .scr "HARD  "
        .byte $FF

NTITLE  = 7
ttab_lo: .byte <t0,<t1,<t2,<t3,<t4,<t5,<t6
ttab_hi: .byte >t0,>t1,>t2,>t3,>t4,>t5,>t6
t0:     .byte 4,36
        .scr "GATHER NECTAR AND CARRY IT HOME"
        .byte $FF
t1:     .byte 8,46
        .scr "BEFORE THE SUN GOES DOWN"
        .byte $FF
t2:     .byte 3,60
        .scr "A / Z  UP AND DOWN   ARROWS  FLY"
        .byte $FF
t3:     .byte 3,70
        .scr "SPACE HOVER   ESC PAUSE   S SOUND"
        .byte $FF
t4:     .byte 6,82
        .scr "KEYS 1 2 3 SET SKILL:"
        .byte $FF
t5:     .byte 10,94
        .scr "PRESS K FOR KEYBOARD"
        .byte $FF
t6:     .byte 10,103
        .scr "   OR J FOR JOYSTICK"
        .byte $FF

s_demo: .byte 1,0
        .scr "DEMO      PRESS K OR J TO PLAY        "
        .byte $FF
s_stat0: .byte 1,0
        .scr "SCORE          DAY       BEES"
        .byte $FF
s_stat1: .byte 1,8
        .scr "LOAD           HIVE   /    SUN"
        .byte $FF
s_gameover: .byte 15,80
        .scr " GAME OVER "
        .byte $FF
s_daydone: .byte 11,80
        .scr " THE HIVE IS FULL! "
        .byte $FF
