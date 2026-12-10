; HONEY RUN - src/enemies.s: birds, wasps and spiders
; (part of the program; assembled through src/bee.s)

; ============================================================
;  ENEMIES
;  Six slots.  Every frame: perhaps start a new one, then move
;  each, drop it when it is far off screen, test it against the bee.
; Scratch: A X Y, tmp..tmp+2
; ============================================================
update_enemies:
        dec spawntmr
        bne ue_upd
        jsr rnd
        and #15
        clc
        adc spawnbase
        sta spawntmr
        ldx #NENT-1
ue_find:
        lda ETYPE,x
        beq ue_spawn
        dex
        bpl ue_find
        bmi ue_upd
ue_spawn:
        stx eidx
        jsr spawn
ue_upd: ldx #NENT-1
ue_loop:
        stx eidx
        lda ETYPE,x
        beq ue_next
        jsr move_entity
ue_next:
        ldx eidx
        dex
        bpl ue_loop
        rts

; ---- start an enemy in slot eidx
; It appears just off screen, three times out of four on the side
; the bee is facing.  Type from 3 random bits: 0-3 bird, 4-5 wasp
; (from level 2, else a bird), 6-7 spider (at most two at once).
; Scratch: A X Y, tmp..tmp+2
spawn:  jsr rnd
        sta tmp
        lda bdir                ; mostly from the side the bee faces
        sta tmp+1
        lda tmp
        and #$C0
        bne sp_side
        lda tmp+1
        eor #1
        sta tmp+1
sp_side:
        ldx eidx
        lda tmp+1
        bne sp_left
        clc
        lda scrpx
        adc #<284
        sta EXL,x
        lda scrpx+1
        adc #>284
        sta EXH,x
        jmp sp_type
sp_left:
        sec
        lda scrpx
        sbc #24
        sta EXL,x
        lda scrpx+1
        sbc #0
        sta EXH,x
sp_type:
        lda #0
        sta ETMR,x
        lda tmp
        and #7
        cmp #6
        bcs sp_spider
        cmp #4
        bcc sp_bird
        ldy level               ; wasps appear from level 2
        cpy #2
        bcc sp_bird
        lda #2
        sta ETYPE,x
        lda #160
        sta ETMR,x
        lda #0
        sta EVX,x
        sta EVY,x
        jsr rnd
        and #63
        clc
        adc #40
        ldx eidx
        sta EY,x
        rts
sp_spider:
        ldy #NENT-1             ; at most two spiders
        lda #0
        sta tmp+2
sp_c:   lda ETYPE,y
        cmp #3
        bne sp_n
        inc tmp+2
sp_n:   dey
        bpl sp_c
        lda tmp+2
        cmp #2
        bcs sp_bird
        lda #3
        sta ETYPE,x
        lda #20
        sta EY,x
        lda #2
        sta EVY,x
        lda #0
        sta EVX,x
        rts
sp_bird:
        lda #1
        sta ETYPE,x
        sta EVY,x
        lda birdspd
        ldy tmp+1
        bne sp_b1
        eor #$FF
        clc
        adc #1
sp_b1:  sta EVX,x
        jsr rnd
        and #127
        clc
        adc #24
        ldx eidx
        sta EY,x
        rts

; ---- move enemy X (A = type), remove it when far away, test for a hit
;   bird    flies straight across at birdspd, bobbing up and down
;   wasp    steers towards the bee for ETMR frames, then tires and
;           flies off the top of the screen
;   spider  goes down and up its thread between lines 21 and 156
; Scratch: A Y, tmp..tmp+1
move_entity:
        cmp #2
        beq me_wasp
        bcs me_spider
        lda frame               ; bird: gentle bobbing
        and #7
        bne me_b1
        lda EVY,x
        eor #$FE
        sta EVY,x
me_b1:  clc
        lda EY,x
        adc EVY,x
        sta EY,x
        jmp me_movex
me_wasp:
        lda ETMR,x
        beq me_wflee
        dec ETMR,x
        sec                     ; chase the bee
        lda bxl
        sbc EXL,x
        sta tmp
        lda bxh
        sbc EXH,x
        bmi me_wl
        bne me_wr
        lda tmp
        cmp #4
        bcc me_wy
me_wr:  lda #3
        bne me_wsx
me_wl:  lda #$FD
me_wsx: sta EVX,x
me_wy:  sec
        lda by
        sbc EY,x
        beq me_movex
        bcc me_wup
        cmp #2
        bcc me_movex
        inc EY,x
        inc EY,x
        bne me_movex
me_wup: cmp #$FF
        bcs me_movex
        dec EY,x
        dec EY,x
        jmp me_movex
me_wflee:
        lda EY,x                ; tired: fly away upward
        sec
        sbc #4
        sta EY,x
        cmp #22
        bcs me_movex
        lda #0
        sta ETYPE,x
        rts
me_spider:
        clc
        lda EY,x
        adc EVY,x
        sta EY,x
        cmp #156
        bcc me_s1
        lda #$FE
        sta EVY,x
        bne me_cull
me_s1:  cmp #21
        bcs me_cull
        lda #2
        sta EVY,x
        bne me_cull
me_movex:
        lda EVX,x
        bmi me_neg
        clc
        adc EXL,x
        sta EXL,x
        bcc me_cull
        inc EXH,x
        jmp me_cull
me_neg: clc
        adc EXL,x
        sta EXL,x
        bcs me_cull
        dec EXH,x

; ---- forget an enemy more than about 64 pixels off screen
me_cull:
        sec
        lda EXL,x
        sbc scrpx
        sta tmp
        lda EXH,x
        sbc scrpx+1
        sta tmp+1
        clc
        lda tmp
        adc #64
        sta tmp
        lda tmp+1
        adc #0
        beq me_coll
        cmp #1
        bne me_kill
        lda tmp
        cmp #$A0
        bcc me_coll
me_kill:
        lda #0
        sta ETYPE,x
        rts

; ---- did it touch the bee?
; Two box tests done with one unsigned compare each:
;   0 < enemy x - bee x + cw_off < cw_lim     (boxes overlap in x)
;   0 <= enemy y - bee y + 7 < 15             (tops within 7 lines)
; cw_off is the bee's width less a margin, cw_lim that plus the
; enemy's width, so the boxes are a little smaller than the art.
me_coll:
        ldy ETYPE,x
        sec
        lda EXL,x
        sbc bxl
        sta tmp
        lda EXH,x
        sbc bxh
        sta tmp+1
        clc
        lda tmp
        adc cw_off,y
        sta tmp
        lda tmp+1
        adc #0
        bne me_nohit
        lda tmp
        beq me_nohit
        cmp cw_lim,y
        bcs me_nohit
        sec
        lda EY,x
        sbc by
        clc
        adc #7
        cmp #15
        bcs me_nohit
        lda #1
        sta dead
me_nohit:
        rts

; by enemy type (0 unused, bird, wasp, spider)
cw_off: .byte 0,18,11,11
cw_lim: .byte 0,29,22,22
