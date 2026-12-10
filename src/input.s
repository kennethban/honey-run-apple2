; HONEY RUN - src/input.s: keyboard and joystick
; (part of the program; assembled through src/bee.s)

; ============================================================
;  INPUT
;
;  The Apple II keyboard gives one thing: the last key pressed
;  (KBD), with bit 7 set until the program clears it (KBDSTRB).
;  It cannot report two keys at once or a key being released.
;  So the arrows SET a direction that lasts until changed, and
;  up / down give a hop of a few frames ("vimp").  On machines
;  that also report "some key is down" (akd), an up / down key
;  that is held keeps the hop going.
; Scratch: A X Y, tmp
; ============================================================
read_input:
        jsr read_keys
        lda joymode
        bne ri_ir
        lda akd                 ; where the machine can tell that a key is
        beq ri_ir               ; held, up / down keeps going while it is
        lda lastv
        beq ri_ir
        lda KBD
        bmi ri_ir               ; a new key is waiting: next frame
        lda KBDSTRB             ; bit 7 = a key is being held down
        bmi ri_held
ri_ir:  rts
ri_held:
        lda vimp
        beq ri_ir
        lda #2
        sta vimp
        rts

; ---- act on a new key, if there is one
; ESC pauses, S cycles the sound setting; the rest only in
; keyboard mode.  In joystick mode goes on to read_joy.
; Scratch: A X Y, tmp
read_keys:
        lda KBD
        bmi rk_1
        jmp read_joy
rk_1:
        bit KBDSTRB
        and #$7F
        cmp #$60
        bcc rk_k
        and #$5F                ; lower case to upper
rk_k:   cmp #$1B
        bne rk_k1
        jmp wait_key            ; ESC pauses
rk_k1:  cmp #'S'
        bne rk_k2
        dec sndon               ; S: music and effects / effects / silent
        bpl rk_s1
        lda #2
        sta sndon
rk_s1:  rts
rk_k2:  ldx joymode
        bne read_joy
        cmp #'A'
        beq rk_up
        cmp #'I'
        beq rk_up
        cmp #$0B
        beq rk_up
        cmp #'Z'
        beq rk_dn
        cmp #'M'
        beq rk_dn
        cmp #$0A
        beq rk_dn
        cmp #$08
        beq rk_lf
        cmp #'J'
        beq rk_lf
        cmp #$15
        beq rk_rt
        cmp #'K'
        beq rk_rt
        cmp #' '
        bne rk_done
        lda #0                  ; space: hover
        sta bvx
        sta bvy
        sta vimp
rk_done:
        rts
rk_up:  lda #$FD
        bne rk_v
rk_dn:  lda #3
rk_v:   sta bvy
        lda #6
        sta vimp
        lda #1
        sta lastv
        rts
rk_lf:  lda #$FC
        sta bvx
        lda #1
        sta bdir
        lda #0
        sta lastv
        rts
rk_rt:  lda #4
        sta bvx
        lda #0
        sta bdir
        sta lastv
        rts

; ---- joystick
; A paddle is read by starting its timer (PTRIG) and counting how
; long bit 7 of PADDLn stays set; the count is proportional to
; the stick position.  Both axes are counted in one fixed-length
; loop (78 passes) so the frame time does not depend on the
; stick.  Counts under 35 mean left / up, over 78 right / down.
read_joy: lda joymode
        beq rk_done
        ldx #0                  ; time both paddles in one loop
        ldy #0
        lda #78                 ; (78 passes: any more could not change
        sta tmp                 ; the answer)
        lda PTRIG
rj_l:   lda PADDL0
        bpl rj_a
        inx
rj_a:   lda PADDL0+1
        bpl rj_b
        iny
rj_b:   dec tmp
        bne rj_l
        cpx #35
        bcs rj_x1
        lda #$FC
        sta bvx
        lda #1
        sta bdir
        bne rj_y
rj_x1:  cpx #78
        bcc rj_x0
        lda #4
        sta bvx
        lda #0
        sta bdir
        beq rj_y
rj_x0:  lda #0
        sta bvx
rj_y:   cpy #35
        bcs rj_y1
        lda #$FD
        sta bvy
        rts
rj_y1:  cpy #78
        bcc rj_y0
        lda #3
        sta bvy
        rts
rj_y0:  lda #0
        sta bvy
        rts
