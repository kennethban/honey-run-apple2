; HONEY RUN - src/world.s: building a meadow; random numbers
; (part of the program; assembled through src/bee.s)

; ============================================================
;  WORLD GENERATION
;  A new random meadow for each day, written into the tile map:
;  grass tufts on the bottom row, the hive at the left end, then
;  from column 14 on a string of objects with gaps of 1-4 columns
;  - trees (1 in 8), flytraps (1 in 8, from level 2) and flowers -
;  and last a few clouds.  Flowers are also entered in the flower
;  table; those further right may be of a richer kind.
; Scratch: A X Y, ptr, tmp, tmp+2..tmp+4
; ============================================================
gen_world:
        lda #<MAP
        sta ptr
        lda #>MAP
        sta ptr+1
        ldy #0
        tya
gw_c:   sta (ptr),y
        iny
        bne gw_c
        inc ptr+1
        ldx ptr+1
        cpx #(MAP>>8)+ROWS
        bne gw_c
        ldx #0
        stx FNUM
        stx gcol
gw_g:   jsr rnd                 ; grass tufts along the ground
        and #3
        beq gw_gn
        cmp #3
        beq gw_gn
        asl
        clc
        adc #T_GRASS-2
        sta stile
        lda gcol
        sta scolw
        lda #GROUNDROW
        sta srow
        lda #1
        sta stw
        sta sth
        jsr stamp
gw_gn:  inc gcol
        bne gw_g

        lda #T_HIVE             ; the hive on its stump, at the left end
        sta stile
        lda #3
        sta scolw
        lda #12
        sta srow
        lda #4
        sta stw
        sta sth
        jsr stamp
        lda #4
        sta scolw
        lda #16
        sta srow
        jsr trunk_down

        lda #14
        sta gcol
gw_o:   jsr rnd
        and #7
        beq gw_tree
        cmp #1
        bne gw_flower
        lda level               ; flytraps appear from level 2
        cmp #2
        bcc gw_flower
        jsr rnd                 ; flytrap
        and #3
        sta gh
        lda #STEMROW
        sec
        sbc gh
        sta grow
        lda #T_TRAP
        sta stile
        jmp gf_place
gw_tree:
        jsr rnd
        and #3
        clc
        adc #7
        sta grow
        lda #T_CANOPY
        sta stile
        lda gcol
        sta scolw
        lda grow
        sta srow
        lda #6
        sta stw
        lda #3
        sta sth
        jsr stamp
        lda gcol
        clc
        adc #2
        sta scolw
        lda grow
        clc
        adc #3
        sta srow
        jsr trunk_down
        lda #6
        jmp gw_adv
gw_flower:
        lda FNUM
        cmp #64
        bcs gw_tree
        jsr rnd                 ; stem height
        and #7
        cmp #6
        bcc gf_1
        sbc #4
gf_1:   sta gh
        lda #STEMROW
        sec
        sbc gh
        sta grow
        jsr rnd                 ; richer flowers further from the hive
        and #3
        sta gt
        lda gcol
        lsr
        lsr
        lsr
        lsr
        lsr
        lsr
        cmp gt
        bcs gf_2
        sta gt
gf_2:   ldx FNUM
        lda gcol
        sta FCOL,x
        lda grow
        sta FROW,x
        ldy gt
        iny
        tya
        sta FNEC,x
        inc FNUM
        lda gt
        asl
        asl
        asl
        clc
        adc #T_BLOSSOM
        sta stile
gf_place:
        lda gcol
        sta scolw
        lda grow
        sta srow
        lda #2
        sta stw
        sta sth
        jsr stamp
        lda grow
        clc
        adc #2
        sta grow
gf_s:   jsr rnd
        and #3
        beq gf_leaf
        lda #T_STEM
        bne gf_s1
gf_leaf:
        lda #T_STEMLEAF
gf_s1:  sta stile
        lda grow
        sta srow
        lda #2
        sta stw
        lda #1
        sta sth
        jsr stamp
        inc grow
        lda grow
        cmp #ROWS
        bcc gf_s
        lda #2
gw_adv: sta gh
        jsr rnd
        and #3
        sec                     ; gap of 1-4 columns
        adc gh
        clc
        adc gcol
        sta gcol
        cmp #244
        bcs gw_cl0
        jmp gw_o

gw_cl0: jsr rnd                 ; clouds
        and #7
        sta gcol
gw_cl:  jsr rnd
        and #3
        sta srow
        lda #T_CLOUD
        sta stile
        lda gcol
        sta scolw
        lda #4
        sta stw
        lda #2
        sta sth
        jsr stamp
        jsr rnd
        and #15
        clc
        adc #10
        adc gcol
        bcs gw_done
        sta gcol
        cmp #248
        bcc gw_cl
gw_done:
        lda quota               ; a meadow must hold the day's quota and
        clc                     ; 8 to spare, or it is thrown away
        adc #8
        sta tmp
        lda #0
        ldx FNUM
        beq gw_again
gw_n:   clc
        adc FNEC-1,x
        bcs gw_ok               ; (over 255: plenty)
        dex
        bne gw_n
        cmp tmp
        bcs gw_ok
gw_again:
        jmp gen_world
gw_ok:  rts

; ---- a tree trunk from row srow down to the ground, at column scolw
; Scratch: A Y, ptr, tmp+2..tmp+4
trunk_down:
        lda srow
        sta grow
td_l:   lda #T_TRUNK
        sta stile
        lda grow
        sta srow
        lda #2
        sta stw
        lda #1
        sta sth
        jsr stamp
        inc grow
        lda grow
        cmp #ROWS
        bcc td_l
        rts

; ---- write a stw x sth block of consecutive tiles at scolw, srow
; Tile ids come in pairs: even id = the art drawn for an even map
; column, id + 1 = for an odd one.  The view only ever moves by
; an even number of pixels, so a map column keeps its parity on
; screen and the right version can be chosen here, once.
; Scratch: A Y, ptr, tmp+2..tmp+4
stamp:  lda srow
        sta tmp+2
        lda sth
        sta tmp+3
st_row: lda tmp+2
        clc
        adc #>MAP
        sta ptr+1
        lda #0
        sta ptr
        ldy scolw
        lda stw
        sta tmp+4
st_col: tya                     ; odd map columns use the odd-column art
        and #1
        ora stile
        sta (ptr),y
        lda stile
        clc
        adc #2
        sta stile
        iny
        dec tmp+4
        bne st_col
        inc tmp+2
        dec tmp+3
        bne st_row
        rts

; ---- random number: 8 fresh bits in A (uses X)
; A 16-bit Galois shift register, clocked 8 times.  The seed is
; stirred by how long the player takes on the title page.
; Scratch: A X
rnd:    ldx #8
rn_l:   lsr seed+1
        ror seed
        bcc rn_n
        lda seed+1
        eor #$B4
        sta seed+1
rn_n:   dex
        bne rn_l
        lda seed
        rts
