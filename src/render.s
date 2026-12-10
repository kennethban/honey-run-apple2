; HONEY RUN - src/render.s: the renderer: background rows, sprites, threads, page flip
; (part of the program; assembled through src/bee.s)

; ============================================================
;  RENDER one frame on the hidden page, then flip
;
;  1. erase the spider threads drawn on this page two frames ago
;  2. background: 20 rows, each scanned right to left (r_row)
;  3. enemies, then the bee, as masked sprites on top
;  4. show the page and make the other one the drawing page
;
;  Nothing is cleared wholesale.  A cell is written when the map
;  has a tile for it, when a tile to its right spills into it, or
;  when the occupancy map says an older frame left something
;  there.  All other cells are known to be black already.
; ============================================================
; First pick the three cell blitters for the scroll position
; (see gen_data.s): phase 0 needs no shifting, so all three are
; the plain blit0 and the row starts at cell 39; phases 1 and 2
; start at cell 40, the map column just off the right edge,
; whose left part is visible.
; Scratch: A X Y, sptr, dptr, mptr, tmp..tmp+5
render:
        jsr erase_threads
        ldx phase
        lda ph_start,x
        sta rstart
        lda va_lo,x             ; (written into the three jumps to the
        sta jva+1               ; blitters: a patched jmp is 2 cycles
        lda va_hi,x             ; quicker than an indirect one)
        sta jva+2
        lda vb_lo,x
        sta jvb+1
        lda vb_hi,x
        sta jvb+2
        lda vp_lo,x
        sta jvp+1
        lda vp_hi,x
        sta jvp+2
        lda scroll
        sta mrow
        sta rm1+1
        lda #ROWS-1
        sta row

; ---- set up one row
; ln0-ln7 = addresses of its 8 screen lines.  Within one row the
; lines are exactly $0400 apart, so only the first comes from
; the table.  mrow points at this row of the map, offset by the
; scroll, and orow at this row of the occupancy map, so that in
; both, index Y is the screen cell.  The two operands in the
; scan loop below (rm1, ro1) are patched to the same addresses:
; absolute,Y is a cycle faster than (zp),Y and that loop runs
; about 700 times a frame.
r_row:  ldx row
        txa
        clc
        adc pagerow
        tay
        lda rowcnt,x            ; no tiles in view on this row and nothing
        ora rowdirty,y          ; left on this page: nothing to do
        bne r_rgo
        jmp r_rowdone
r_rgo:  lda rowcnt,x            ; after the scan, only tiles remain
        sta rowdirty,y
        lda row                 ; ---- set up one row
        asl
        asl
        asl
        tax                     ; (first line is 16 + 8 * row)
        lda hgrlo+16,x
        sta ln0
        sta ln1
        sta ln2
        sta ln3
        sta ln4
        sta ln5
        sta ln6
        sta ln7
        lda hgrhi+16,x
        eor pagex
        sta ln0+1               ; the next 7 lines are $400 apart
        clc
        adc #4
        sta ln1+1
        adc #4
        sta ln2+1
        adc #4
        sta ln3+1
        adc #4
        sta ln4+1
        adc #4
        sta ln5+1
        adc #4
        sta ln6+1
        adc #4
        sta ln7+1
        lda row
        adc #>MAP
        sta mrow+1
        sta rm1+2
        lda row
        adc pagerow
        tax
        lda occlo,x
        sta orow
        sta ro1+1
        lda occhi,x
        sta orow+1
        sta ro1+2
        ldy rstart
        cpy #40
        bne r_scan
        lda (mrow),y            ; map column just off the right edge:
        beq r_nxt               ; only its spill is visible
        tax
jvp:    jmp blit0               ; (patched: blitter "vp")

; ---- scan for the next cell that needs work, right to left
; Y = cell.  A cell needs work if the map has a tile there or
; the occupancy map is non-zero.
r_nxt:  dey
        bmi r_rowdone
r_scan:
rm1:    lda MAP,y               ; (operands patched for each row)
ro1:    ora OCCA,y
        bne r_work
        dey
        bpl r_scan
r_rowdone:
        dec row
        bmi r_tiles_done
        jmp r_row

; ---- a cell that needs work and has nothing spilling into it
; No tile: something older is on screen here, so blank the 8
; bytes and clear the occupancy flag.  Tile: mark the cell and
; jump to blitter "va" with X = tile id, Y = cell.  The blitter
; comes back to r_nxt, or to r_pnext if the tile spills left.
r_work: lda (mrow),y
        bne r_tile
        sta (orow),y            ; empty now, but something was drawn here
        sta (ln0),y
        sta (ln1),y
        sta (ln2),y
        sta (ln3),y
        sta (ln4),y
        sta (ln5),y
        sta (ln6),y
        sta (ln7),y
        dey
        bpl r_scan
        bmi r_rowdone
r_tile: tax
        sta (orow),y            ; (any non-zero value marks the cell)
jva:    jmp blit0               ; (patched: blitter "va")

; ---- the tile just drawn spills into the cell on its left
; pd0-pd7 hold the spilled bits.  If that cell has a tile too,
; blitter "vb" ORs them in while drawing it (and may spill in
; turn).  If it is empty, the spill is all there is to store.
r_pnext:                        ; the tile just drawn spills to the left
        dey
        bmi r_rowdone
        lda (mrow),y
        bne r_tileb
        lda #1
        sta (orow),y
        lda pd0
        sta (ln0),y
        lda pd1
        sta (ln1),y
        lda pd2
        sta (ln2),y
        lda pd3
        sta (ln3),y
        lda pd4
        sta (ln4),y
        lda pd5
        sta (ln5),y
        lda pd6
        sta (ln6),y
        lda pd7
        sta (ln7),y
        jmp r_nxt
r_tileb:
        tax
        sta (orow),y
jvb:    jmp blit0               ; (patched: blitter "vb")

; first cell and blitters for phase 0, 1, 2 (shift 0, 4, 1 pixels)
ph_start: .byte 39,40,40
; Padding per phase: (ph_wait - 1) * 256 + ph_fine passes of a 5-cycle
; loop (6 if the loop happens to straddle a page).  Tuned by measuring:
; tools/test_game.py fails if the three phases drift apart.
ph_wait: .byte 7,0,3
ph_fine: .byte 169,0,216
va_lo:  .byte <blit0,<blita_4,<blita_1
va_hi:  .byte >blit0,>blita_4,>blita_1
vb_lo:  .byte <blit0,<blitb_4,<blitb_1
vb_hi:  .byte >blit0,>blitb_4,>blitb_1
vp_lo:  .byte <blit0,<prime_4,<prime_1
vp_hi:  .byte >blit0,>prime_4,>prime_1

; ---- sprites: enemies first, the bee on top
; Sprite x is passed as screen x + 28 so that a sprite partly off
; the left edge still has a positive x.
r_tiles_done:
        ldx #NENT-1             ; enemies
r_ent:  stx eidx
        lda ETYPE,x
        beq r_nent
        jsr draw_entity
r_nent: ldx eidx
        dex
        bpl r_ent

        sec                     ; the bee
        lda bxl
        sbc scrpx
        sta sprpx
        lda bxh
        sbc scrpx+1
        sta sprpx+1
        clc
        lda sprpx
        adc #28
        sta sprpx
        bcc r_b1
        inc sprpx+1
r_b1:   lda by
        sta spry
        lda bdir
        asl
        sta tmp
        lda frame
        and #1
        ora tmp
        tax
        jsr draw_sprite

        lda dcount              ; the bee has just been caught:
        beq r_nosp              ; sparks, on top of everything
        jsr draw_sparks
r_nosp:
        ldx phase               ; the three scroll positions take
        lda ph_wait,x           ; different times to draw: wait a little
        beq r_flip              ; after the quick ones, so that the
        ldy ph_fine,x           ; scroll is evenly paced
        tax
r_wait: dey
        bne r_wait
        dex
        bne r_wait
r_flip: lda page                ; flip
        bne r_p2
        bit LOWSCR
        lda #1
        jmp set_page
r_p2:   bit HISCR
        lda #0
        jmp set_page

; ------------------------------------------------------------
;  draw_sprite: image X at screen x = sprpx - 28, top line spry,
;  on the page being drawn, through its mask, clipped left/right.
;
;  Every image is stored 7 times, shifted right by 0,2,..12
;  pixels inside a block of whole bytes, each with a mask (bit
;  set = keep the background).  So drawing is: find the byte
;  column (x / 14 * 2), pick the copy for the remainder, then
;  for every byte   screen = (screen AND mask) OR image.
;  Steps of 2 pixels keep the colours right (see gfx.py).
;  The cells touched are flagged in the occupancy map so that the
;  background pass removes the sprite two frames later.
;  Needs the sprite wholly inside the playfield: top line 16 or
;  more, bottom line 176 or less (there is no vertical clipping).
;  Also changes scol, sw, sh, c0, c1, sext, orow, nrows and spry.
; Scratch: A X Y, sptr, dptr, mptr, tmp
; ------------------------------------------------------------
draw_sprite:
        lda sprpx+1
        lsr
        lda sprpx
        ror
        tay                     ; x / 2
        lda base2,y
        sec
        sbc #4
        sta scol                ; first byte column (may be negative)
        lda mod7,y
        clc
        adc img7,x
        tay
        lda sprlo,y
        sta dptr
        lda sprhi,y
        sta dptr+1
        clc
        lda dptr
        adc varsize,y           ; the mask follows the image
        sta mptr
        lda dptr+1
        adc #0
        sta mptr+1
        clc                     ; copies are stored without their blank
        lda scol                ; byte columns and lines: skip those
        adc varlead,y
        sta scol
        lda varw,y
        sta sw
        clc
        lda spry
        adc imgyo,x
        sta spry
        lda imgh,x
        sta sh
        ldy #0
        sty c0
        sty sext
        lda scol
        bpl ds_pos
        dec sext
        eor #$FF
        clc
        adc #1
        sta c0
ds_pos: lda #40
        sec
        sbc scol
        cmp sw
        bcc ds_c1
        lda sw
ds_c1:  sta c1
        lda c0
        cmp c1
        bcs ds_done
        lda spry                ; mark the cells the sprite touches
        sec
        sbc #16
        lsr
        lsr
        lsr
        sta tmp
        lda spry
        clc
        adc sh
        sbc #16                 ; (carry clear: one less)
        lsr
        lsr
        lsr
        sec
        sbc tmp
        sta nrows
        lda tmp
        clc
        adc pagerow
        tax
ds_mk:  clc
        lda occlo,x
        adc scol
        sta orow
        lda occhi,x
        adc sext
        sta orow+1
        ldy c0
        lda #1
        sta rowdirty,x          ; this row of this page now needs a scan
ds_mk1: sta (orow),y
        iny
        cpy c1
        bne ds_mk1
        inx
        dec nrows
        bpl ds_mk
        ldx spry
ds_line:
        clc
        lda scol
        adc hgrlo,x
        sta sptr
        lda hgrhi,x
        eor pagex
        adc sext
        sta sptr+1
        ldy c0
ds_byte:
        lda (sptr),y
        and (mptr),y
        ora (dptr),y
        sta (sptr),y
        iny
        cpy c1
        bne ds_byte
        clc
        lda dptr
        adc sw
        sta dptr
        bcc ds_1
        inc dptr+1
ds_1:   clc
        lda mptr
        adc sw
        sta mptr
        bcc ds_2
        inc mptr+1
ds_2:   inx
        dec sh
        bne ds_line
ds_done:
        rts

; ---- draw enemy X if it is on screen
; Works out its screen x (+28) and skips it unless that is
; 0..307, i.e. at least partly visible.  The image is chosen by
; type, direction of travel and an animation bit from "frame".
; Scratch: A X Y, sptr, dptr, mptr, tmp..tmp+4
draw_entity:
        sec
        lda EXL,x
        sbc scrpx
        sta sprpx
        lda EXH,x
        sbc scrpx+1
        sta sprpx+1
        clc
        lda sprpx
        adc #28
        sta sprpx
        lda sprpx+1
        adc #0
        sta sprpx+1
        beq de_vis
        cmp #1
        bne de_out
        lda sprpx
        cmp #52
        bcs de_out
de_vis: lda EY,x
        sta spry
        lda frame
        lsr
        lsr
        and #1
        sta tmp+1
        lda ETYPE,x
        cmp #2
        beq de_wasp
        bcs de_spider
        lda #IMG_BIRD_L0
        ldy EVX,x
        bmi de_go
        lda #IMG_BIRD_R0
        bne de_go
de_wasp:
        lda #IMG_WASP_R0
        ldy EVX,x
        bpl de_go
        lda #IMG_WASP_L0
de_go:  ora tmp+1
        tax
        jmp draw_sprite
de_spider:
        jsr draw_thread
        lda frame
        lsr
        lsr
        lsr
        and #1
        ora #IMG_SPIDER_0
        tax
        jmp draw_sprite
de_out: rts

; ---- dotted silk thread from the top of the sky to the spider
; One pixel on every second line, ORed into the screen.  At most
; two threads per page; each is recorded (byte column, last line)
; in THCOL / THEND so erase_threads can remove it.
; Scratch: A X Y, sptr, tmp+2..tmp+4
draw_thread:
        sec
        lda sprpx
        sbc #21
        sta tmp+2
        lda sprpx+1
        sbc #0
        bmi dt_out
        lsr
        lda tmp+2
        ror
        tay
        cpy #140
        bcs dt_out
        ldx page
        lda THN,x
        cmp #2
        bcs dt_out
        inc THN,x
        sta tmp+2
        txa
        asl
        adc tmp+2
        tax                     ; record so it can be erased later
        lda pxdiv7,y
        sta THCOL,x
        sta tmp+3
        lda spry
        sta THEND,x
        ldx mod7,y
        lda threadbit,x
        sta tmp+4
        ldx #16
        ldy tmp+3
dt_l:   lda hgrlo,x
        sta sptr
        lda hgrhi,x
        eor pagex
        sta sptr+1
        lda (sptr),y
        ora tmp+4
        sta (sptr),y
        inx
        inx
        cpx spry
        bcc dt_l
dt_out: rts

; ---- remove the threads drawn on this page two frames ago
; Blanks the whole byte on each dotted line.  Any tile there is
; redrawn by the background pass that follows.
; Scratch: A X Y, sptr, tmp..tmp+2
erase_threads:
        ldx page
        lda THN,x
        beq et_done
        sta tmp+1
        lda #0
        sta THN,x
        txa
        asl
        sta tmp
et_rec: dec tmp+1
        bmi et_done
        lda tmp
        clc
        adc tmp+1
        tax
        lda THEND,x
        sta tmp+2
        ldy THCOL,x
        ldx #16
et_l:   lda hgrlo,x
        sta sptr
        lda hgrhi,x
        eor pagex
        sta sptr+1
        lda #0
        sta (sptr),y
        inx
        inx
        cpx tmp+2
        bcc et_l
        jmp et_rec
et_done:
        rts
