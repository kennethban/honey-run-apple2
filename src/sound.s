; HONEY RUN - src/sound.s: tones, tunes and the in-game music
; (part of the program; assembled through src/bee.s)

; ============================================================
;  SOUND
;  tone: A = pitch (delay), X = length (half cycles)
;  Each pass clicks the speaker and waits  5 * A + 11  CPU cycles,
;  so the frequency is about 1020484 / (2 * (5 * A + 11)) Hz.
;  Does nothing when sound is off.  Also changes tonep.
; Scratch: X Y
; ============================================================
tone:   ldy sndon
        beq tn_r
        sta tonep
tn_l:   bit SPKR
        ldy tonep
tn_d:   dey
        bne tn_d
        dex
        bne tn_l
tn_r:   rts

; ---- play the tune at A (low), X (high); nothing else happens meanwhile
; Scratch: A X Y, tmp
play_tune:
        sta tuneptr
        stx tuneptr+1
pt_l:   jsr tune_step
        bcc pt_l
        rts

; ---- play the next note of the tune at tuneptr: note number, length in
;      ticks.  Carry set at the end of the tune ($FF).
; Scratch: A X Y, tmp
tune_step:
        ldy #0
        lda (tuneptr),y
        bmi tu_end
        sta tunenote
        iny
        lda (tuneptr),y
        sta tunelen
        clc
        lda tuneptr
        adc #2
        sta tuneptr
        bcc tu_l
        inc tuneptr+1
tu_l:   ldx tunenote
        beq tu_rest
        lda sndon
        beq tu_rest
        lda notect,x
        tay
        lda notep,x
        sty tmp
        ldx tmp
        jsr tone
        jmp tu_n
tu_rest:
        ldx #47                 ; a silent tick
        ldy #0
tu_d:   dey
        bne tu_d
        dex
        bne tu_d
tu_n:   dec tunelen
        bne tu_l
        ldx #5                  ; a short gap separates the notes
        ldy #0
tu_g:   dey
        bne tu_g
        dex
        bne tu_g
        clc
        rts
tu_end: sec
        rts

; ---- in-game tune: one short note every fourth frame
; Scratch: A X Y
game_music:
        lda sndon
        cmp #2
        bne gm_r
        lda frame
        and #3
        bne gm_r
        ldx gnote
        inx
        cpx #GTLEN
        bcc gm_1
        ldx #0
gm_1:   stx gnote
        ldy tune_game,x
        beq gm_r
        ldx notecb,y
        lda notep,y
        jmp tone
gm_r:   rts
