; HONEY RUN - src/demo.s: the bee that flies itself
; (part of the program; assembled through src/bee.s)

; ------------------------------------------------------------
;  DEMO: the bee flies itself.  It cruises high, drops onto the
;  nearest flower that still has nectar, and goes home when it
;  has a good load.
; Scratch: A X, tmp..tmp+3
; ------------------------------------------------------------
demo_ai:
        lda #0
        sta bvx
        sta bvy
        lda dhome
        bne da_home
        lda load
        cmp #6
        bcs da_sethome
        ldx #0
da_f:   cpx FNUM
        bcs da_sethome
        lda FNEC,x
        bne da_fl
        inx
        bne da_f
da_sethome:
        lda #1
        sta dhome
da_home:
        lda load
        bne da_h1
        sta dhome
da_h1:  lda #34                 ; a spot over the hive
        sta tmp
        lda #0
        sta tmp+1
        lda #124
        sta tmp+2
        bne da_go
da_fl:  lda FCOL,x              ; flower head: x = column * 7
        sta tmp
        lda #0
        sta tmp+1
        asl tmp
        rol tmp+1
        asl tmp
        rol tmp+1
        asl tmp
        rol tmp+1
        sec
        lda tmp
        sbc FCOL,x
        sta tmp
        bcs da_f1
        dec tmp+1
da_f1:  lda FROW,x
        asl
        asl
        asl
        clc
        adc #18
        sta tmp+2
da_go:  sec
        lda tmp
        sbc bxl
        sta tmp+3
        lda tmp+1
        sbc bxh
        bmi da_neg
        bne da_right
        lda tmp+3
        cmp #4
        bcc da_vert
da_right:
        lda #4
        sta bvx
        lda #0
        sta bdir
        beq da_alt
da_neg: cmp #$FF
        bne da_left
        lda tmp+3
        cmp #$FD
        bcs da_vert
da_left:
        lda #$FC
        sta bvx
        lda #1
        sta bdir
da_alt: lda by                  ; travel above the tree tops
        cmp #44
        bcc da_r
        lda #$FD
        sta bvy
da_r:   rts
da_vert:
        lda by
        clc
        adc #2
        cmp tmp+2
        bcc da_dn
        lda tmp+2
        clc
        adc #2
        cmp by
        bcc da_up
        rts
da_dn:  lda #3
        sta bvy
        rts
da_up:  lda #$FD
        sta bvy
        rts
