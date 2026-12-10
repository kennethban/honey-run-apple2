; HONEY RUN - src/sparks.s: the sparks that fly when the bee is caught
; (part of the program; assembled through src/bee.s)

; ============================================================
;  SPARKS
;  When the bee is caught, six sparks fly out from where it was
;  while it starts to tumble: four along the axes and two on
;  the diagonals.  They last 7 frames (every second one only 3)
;  and fall a little, as if under gravity.
;
;  A spark is 4 pixels wide and 3 lines high.  Even-numbered
;  sparks are orange where the sky is empty; over a flower or a
;  stem they have to be white like the odd ones, because a screen
;  byte has one palette bit for all of its 7 pixels.
;
;  Nothing erases a spark.  It marks the cells it touches in the
;  occupancy map, and the renderer blanks them the next time it
;  draws that page, as it does for sprites.
; ============================================================
NSPARK  = 6
SPARKLIFE = 7                   ; frames

; ---- start the sparks at the middle of the bee
; Scratch: A X Y, tmp..tmp+1
spark_init:
        sec                     ; screen x of the bee + 5 ...
        lda bxl
        sbc scrpx
        sta tmp
        lda bxh
        sbc scrpx+1
        sta tmp+1
        clc
        lda tmp
        adc #5
        sta tmp
        bcc si_1
        inc tmp+1
si_1:   lsr tmp+1               ; ... halved, so that it fits a byte
        ror tmp
        lda by
        clc
        adc #3
        tay
        ldx #NSPARK-1
si_l:   lda tmp
        sta SPX,x
        tya
        sta SPY,x
        dex
        bpl si_l
        rts

; ---- move and draw the sparks; called by render while dcount is
;      counting the 12 frames of the tumble down from 12
; Sparks that have left the playfield are skipped (but keep
; moving).  In the loop: tmp = byte column, tmp+1 = which of the
; 7 pixel positions, tmp+2 = lines left, tmp+3 = line, tmp+4 =
; spark, tmp+5 = frame (1-7).
; Scratch: A X Y, sptr, tmp..tmp+5
draw_sparks:
        lda #13
        sec
        sbc dcount              ; frame 1, 2, 3 ...
        cmp #SPARKLIFE+1
        bcc dk_go
        rts
dk_go:  sta tmp+5
        ldx #NSPARK-1
dk_l:   stx tmp+4
        lda SPX,x               ; move
        clc
        adc sp_vx,x
        sta SPX,x
        lda SPY,x
        clc
        adc sp_vy,x
        sta SPY,x
        txa                     ; odd sparks go out after 3 frames
        lsr
        bcc dk_live
        lda tmp+5
        cmp #4
        bcs dk_next
dk_live:
        lda SPX,x               ; off the left or right edge?
        cmp #139                ; (x / 2; a spark is 4 pixels wide)
        bcs dk_next
        ldy tmp+5
        lda SPY,x
        clc
        adc sp_grav-1,y         ; the fall so far
        bcs dk_next
        cmp #16                 ; above or below the playfield?
        bcc dk_next
        cmp #174
        bcs dk_next
        sta tmp+3
        ldy SPX,x
        lda pxdiv7,y
        sta tmp                 ; byte column
        lda mod7,y
        sta tmp+1               ; pixel position within the byte
        lda #3
        sta tmp+2
dk_line:
        ldx tmp+3               ; screen line
        lda hgrlo,x
        sta sptr
        lda hgrhi,x
        eor pagex
        sta sptr+1
        txa                     ; its row, to mark the cell as drawn on
        sec
        sbc #16
        lsr
        lsr
        lsr
        clc
        adc pagerow
        tax
        lda occlo,x
        sta orow
        lda occhi,x
        sta orow+1
        lda #1
        sta rowdirty,x
        ldy tmp
        sta (orow),y
        ldx tmp+1
        jsr dk_put
        ldx tmp+1               ; does it reach into the next byte?
        lda sp_w+7,x
        beq dk_nl
        iny
        lda #1
        sta (orow),y
        txa
        clc
        adc #7
        tax
        jsr dk_put
dk_nl:  inc tmp+3
        dec tmp+2
        bne dk_line
dk_next:
        ldx tmp+4
        dex
        bmi dk_r
        jmp dk_l
dk_r:   rts

; one byte of a spark: X = pattern (0-6 first byte, 7-13 second),
; Y = byte column.  Orange only for even sparks on an empty byte.
; Scratch: A
dk_put: lda tmp+4
        lsr
        bcs dk_w
        lda (sptr),y
        bne dk_w
        lda sp_o,x
        sta (sptr),y
        rts
dk_w:   lda (sptr),y
        ora sp_w,x
        sta (sptr),y
        rts

; speeds: x in units of 2 pixels (so colours stay put), y in lines
sp_vx:  .byte 2,0,$FE,0,1,$FF
sp_vy:  .byte 0,4,0,$FC,2,$FE
sp_grav: .byte 0,1,3,5,8,12,16  ; frame * frame / 3
; Pixel patterns.  A spark starts on an even pixel, which can be at
; bit 0,2,4,6,1,3,5 of its byte (indexed as mod7 gives it).  First
; the 7 patterns for that byte, then the 7 for the byte after it.
sp_w:   .byte $0F,$3C,$70,$40,$1E,$78,$60    ; white: 4 pixels
        .byte $00,$00,$01,$07,$00,$00,$03
sp_o:   .byte $8A,$A8,$A0,$00,$94,$D0,$C0    ; orange: the 2 odd pixels,
        .byte $00,$00,$81,$85,$00,$00,$82    ; palette bit set
