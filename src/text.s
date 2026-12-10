; HONEY RUN - src/text.s: text and the status panel
; (part of the program; assembled through src/bee.s)

; ============================================================
;  TEXT and STATUS PANEL
;  Text goes on BOTH pages at once, so it survives page flipping
;  without being redrawn.  Characters are 7 x 8 pixels, one screen
;  byte wide, in the font's own code (.scr strings).
; ============================================================
; print: string at ptr = byte column, top line, characters, $FF
; Scratch: A X Y, gptr, sptr, dptr, tcol, tline, tmp
print:  ldy #0
        lda (ptr),y
        sta tcol
        iny
        lda (ptr),y
        sta tline
        iny
pr_l:   lda (ptr),y
        bmi pr_r
        sty mi
        jsr putc
        ldy mi
        inc tcol
        iny
        bne pr_l
pr_r:   rts

; ---- character A at tcol, tline, on both pages
; The glyph is at font + 8 * A.  dptr is sptr with the high byte
; EOR $60, the same line on the other page.
; Scratch: A X Y, gptr, sptr, dptr, tmp
putc:   ldx #0
        stx gptr+1
        asl
        rol gptr+1
        asl
        rol gptr+1
        asl
        rol gptr+1
        clc
        adc #<font
        sta gptr
        lda gptr+1
        adc #>font
        sta gptr+1
        ldx tline
        ldy #0
pc_l:   clc
        lda hgrlo,x
        adc tcol
        sta sptr
        sta dptr
        lda hgrhi,x
        adc #0
        sta sptr+1
        eor #$60
        sta dptr+1
        lda (gptr),y
        sty tmp
        ldy #0
        sta (sptr),y
        sta (dptr),y
        ldy tmp
        inx
        iny
        cpy #8
        bne pc_l
        rts

; ---- two BCD digits of A at tcol, advancing tcol
; Scratch: A X Y, gptr, sptr, dptr, tcol, tmp
putbcd: pha
        lsr
        lsr
        lsr
        lsr
        clc
        adc #C_DIGIT
        jsr putc
        inc tcol
        pla
        and #$0F
        clc
        adc #C_DIGIT
        jsr putc
        inc tcol
        rts

; ---- A (0-99) as two decimal digits at tcol, advancing tcol
; Scratch: A X Y, gptr, sptr, dptr, tcol, tmp
putdec: ldx #0                  ; A = 0..99
ptd_l:  cmp #10
        bcc pd_1
        sbc #10
        inx
        bne ptd_l
pd_1:   pha
        txa
        clc
        adc #C_DIGIT
        jsr putc
        inc tcol
        pla
        clc
        adc #C_DIGIT
        jsr putc
        inc tcol
        rts

; ---- the whole status panel (two text lines at the top)
; Scratch: A X Y, ptr, gptr, sptr, dptr, tcol, tline, tmp
draw_status:
        lda #<s_stat0
        sta ptr
        lda #>s_stat0
        sta ptr+1
        jsr print
        lda #<s_stat1
        sta ptr
        lda #>s_stat1
        sta ptr+1
        jsr print
        jsr draw_score
        lda #20
        sta tcol
        lda #0
        sta tline
        lda day
        jsr putdec
        jsr draw_lives
        jsr draw_load
        jsr draw_hive
        jsr draw_sun
        lda demo
        beq dr_rts
        lda #<s_demo
        sta ptr
        lda #>s_demo
        sta ptr+1
        jmp print

; ---- score as six digits (nothing in the demo: a banner is there)
; Scratch: A X Y, gptr, sptr, dptr, tcol, tline, tmp
draw_score:
        lda demo
        bne dr_rts
        lda #7
        sta tcol
        lda #0
        sta tline
        lda score+2
        jsr putbcd
        lda score+1
        jsr putbcd
        lda score
        jmp putbcd

dr_rts: rts

; ---- bees left
; Scratch: A X Y, gptr, sptr, dptr, tcol, tline, tmp
draw_lives:
        lda demo
        bne dr_rts
        lda #31
        sta tcol
        lda #0
        sta tline
        lda lives
        clc
        adc #C_DIGIT
        jmp putc

; ---- hive contents / quota
; Scratch: A X Y, gptr, sptr, dptr, tcol, tline, tmp
draw_hive:
        jsr draw_hivecnt
        inc tcol
        lda quota
        jmp putdec

; ---- only the hive's contents (the quota does not change during a day)
; Scratch: A X Y, gptr, sptr, dptr, tcol, tline, tmp
draw_hivecnt:
        lda #21
        sta tcol
        lda #8
        sta tline
        lda hive
        jmp putdec

; ---- one cell of the LOAD meter: character A in cell X (0-7)
; Scratch: A X Y, gptr, sptr, dptr, tcol, tline, tmp
load_cell:
        pha
        txa
        clc
        adc #6
        sta tcol
        lda #8
        sta tline
        pla
        jmp putc

; ---- LOAD meter: 8 cells, "load" of them full
; meter is shared with draw_sun: tcol = where, A = cells to fill.
; Scratch: A X Y, gptr, sptr, dptr, tcol, tline, tmp
draw_load:
        lda #6
        sta tcol
        lda load
meter:  sta mval                ; 8 cells, mval of them full
        lda #8
        sta tline
        lda #0
        sta ti
mt_l:   lda ti
        cmp mval
        lda #C_EMPTY
        bcs mt_1
        lda #C_FULL
mt_1:   jsr putc
        inc tcol
        inc ti
        lda ti
        cmp #8
        bne mt_l
        rts

; ---- SUN meter: sun / 32 + 1 cells (none when it has set)
; Scratch: A X Y, gptr, sptr, dptr, tcol, tline, tmp
draw_sun:
        lda #32
        sta tcol
        lda sun
        beq meter
        lsr
        lsr
        lsr
        lsr
        lsr
        clc
        adc #1
        bne meter

; ---- solid green ground under the playfield, both pages
; Green is "odd pixels lit, palette bit clear": $2A in an even
; byte column, $55 in an odd one (7 pixels a byte, so the pattern
; alternates).
; Scratch: A X Y, sptr, dptr
draw_ground:
        ldx #176
dg_l:   lda hgrlo,x
        sta sptr
        sta dptr
        lda hgrhi,x
        sta sptr+1
        eor #$60
        sta dptr+1
        ldy #39
dg_b:   tya
        lsr
        lda #$2A
        bcc dg_e
        lda #$55
dg_e:   sta (sptr),y
        sta (dptr),y
        dey
        bpl dg_b
        inx
        cpx #192
        bne dg_l
        rts
