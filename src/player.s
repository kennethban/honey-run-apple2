; HONEY RUN - src/player.s: the bee: movement, solid tiles, camera and scrolling
; (part of the program; assembled through src/bee.s)

; ============================================================
;  THE BEE: movement, collision with solid tiles, camera
; ============================================================
; Applies bvx and bvy, one axis at a time, so the bee can slide
; along a tree instead of sticking to it.  A move is refused if
; it would leave the world or the playfield, or if the tile under
; the bee's middle (x + 7, y + 5) would be solid.
; Scratch: A X Y, ptr, tmp..tmp+1, tmp+6..tmp+7
move_bee:
        lda joymode
        ora demo
        bne mb_x
        lda vimp                ; keyboard: vertical moves are short bursts
        beq mb_vz
        dec vimp
        bne mb_x
mb_vz:  lda #0
        sta bvy
mb_x:   lda bvx
        beq mb_y
        jsr try_x
mb_y:   lda bvy
        beq mb_cam
        clc
        adc by
        cmp #16
        bcc mb_cam
        cmp #167
        bcs mb_cam
        sta tmp+7
        clc
        lda bxl
        adc #7
        sta tmp
        lda bxh
        adc #0
        sta tmp+1
        lda tmp+7
        clc
        adc #5
        jsr tile_at
        cmp #T_SOLID
        bcs mb_cam
        lda tmp+7
        sta by

; ---- camera: keep the bee in view, looking ahead
; d = bee x - scrpx is where the bee is on screen.  Facing right
; it should sit left of centre (98..112), facing left right of
; centre (154..168), so there is more view ahead than behind.
; Outside that band the view moves one scroll position; if the
; bee is more than 12 pixels beyond it (after turning round) it
; moves a second one in the same frame.
; Scroll positions are 4, 4 and 6 pixels apart and the bee flies
; 4 a frame, so on a 6 pixel step the bee is given 2 extra
; pixels; that way it stands still on screen while cruising.
mb_cam: lda #0                  ; keep the bee in view, looking ahead
        sta campass
cam_l:  sec
        lda bxl
        sbc scrpx
        sta tmp
        lda bxh
        sbc scrpx+1
        bne cam_r
        lda bdir
        asl
        ora campass
        tax
        lda tmp
        cmp thr_r,x
        bcs cam_r
        cmp thr_l,x
        bcc cam_lf
cam_done:
        rts
cam_r:  jsr step_right
        beq cam_done
        ldx campass             ; second step only when far behind
        bne cam_done
        cmp #6                  ; a 6 pixel step: carry the bee along
        bne cam_n               ; 2 more so it stays put on screen
        lda bvx
        beq cam_n
        bmi cam_n
        lda #2
        jsr try_x
cam_n:  inc campass
        bne cam_l
cam_lf: jsr step_left
        beq cam_done
        ldx campass
        bne cam_done
        cmp #6
        bne cam_n
        lda bvx
        bpl cam_n
        lda #$FE
        jsr try_x
        jmp cam_n
thr_r:  .byte 113,125,169,181   ; facing right: first, second step
thr_l:  .byte 98,86,154,142     ; facing left

; ---- move the view one position.  A = pixels moved (0: at the end)
; The view is always at  scroll * 7 + (0, 4 or 1)  pixels:
;   phase 0 -> 1   +4 pixels, same map column
;   phase 1 -> 2   +4 pixels, next map column (7 + 1 = 4 + 4)
;   phase 2 -> 0   +6 pixels, next map column (14 = 8 + 6)
; All three are even distances, which is what keeps every tile on
; pixels of the same colour.  stepsz is indexed by the phase
; arrived at (right) or left behind (left).
; Scratch: A X Y, ptr, tmp+6..tmp+7
step_right:
        lda scroll
        cmp #MAXSCROLL
        bcs sr_none
        ldx phase
        inx
        cpx #3
        bne sr_1
        ldx #0
sr_1:   stx phase
        cpx #1
        beq sr_px
        lda scroll              ; the left column leaves the view,
        sta tmp+6               ; the one 41 further on enters
        clc
        adc #VIEWW+1
        sta tmp+7
        jsr row_shift
        ldx phase
        inc scroll
        clc
        lda scroll7
        adc #7
        sta scroll7
        bcc sr_px
        inc scroll7+1
sr_px:  clc
        lda scrpx
        adc stepsz,x
        sta scrpx
        bcc sr_2
        inc scrpx+1
sr_2:   lda stepsz,x
        rts
sr_none:
        lda #0
        rts
; Scratch: A X Y, ptr, tmp+6..tmp+7
step_left:
        ldx phase
        bne sl_1
        lda scroll
        beq sr_none
sl_1:   cpx #1
        beq sl_px
        lda scroll
        clc
        adc #40
        sta tmp+6
        lda scroll
        sec
        sbc #1
        sta tmp+7
        jsr row_shift
        ldx phase
        dec scroll
        sec
        lda scroll7
        sbc #7
        sta scroll7
        bcs sl_px
        dec scroll7+1
sl_px:  sec
        lda scrpx
        sbc stepsz,x
        sta scrpx
        bcs sl_2
        dec scrpx+1
sl_2:   lda stepsz,x
        dex
        bpl sl_3
        ldx #2
sl_3:   stx phase
        cmp #0
        rts
stepsz: .byte 6,4,4

; ---- move the bee A pixels sideways (signed) unless a tree or
;      the world's edge is in the way.
; Scratch: A X Y, ptr, tmp..tmp+1, tmp+6
try_x:  tay
        ldx #0
        tya
        bpl tx_1
        dex
tx_1:   clc
        adc bxl
        sta tmp
        txa
        adc bxh
        sta tmp+1
        bmi tx_r                ; left edge of the world
        cmp #>MAXBX
        bcc tx_t
        bne tx_r
        lda tmp
        cmp #<MAXBX
        bcs tx_r                ; right edge of the world
tx_t:   lda tmp
        pha
        lda tmp+1
        pha
        clc
        lda tmp
        adc #7
        sta tmp
        bcc tx_2
        inc tmp+1
tx_2:   lda by
        clc
        adc #5
        jsr tile_at
        tax
        pla
        sta tmp+1
        pla
        sta tmp
        cpx #T_SOLID
        bcs tx_r                ; blocked by a tree
        lda tmp
        sta bxl
        lda tmp+1
        sta bxh
tx_r:   rts

; ---- tile at world x = tmp/tmp+1, screen line A
; Returns the tile id in A (0 = empty) and sets tcw, trow to the
; map column and row.  Dividing a 16-bit x by 7 would be slow, so
; the x is first made relative to the left map column on screen
; (scroll7 = scroll * 7), which leaves a small number that the
; pxdiv7 table (indexed by x / 2) turns into a column.
; Scratch: A Y, ptr, tmp+6
tile_at:
        sec
        sbc #16
        lsr
        lsr
        lsr
        sta trow
        clc
        adc #>MAP
        sta ptr+1
        lda #0
        sta ptr
        sec
        lda tmp
        sbc scroll7
        sta tmp+6
        lda tmp+1
        sbc scroll7+1
        lsr
        lda tmp+6
        ror
        tay
        lda pxdiv7,y
        clc
        adc scroll
        sta tcw
        tay
        lda (ptr),y
        rts
