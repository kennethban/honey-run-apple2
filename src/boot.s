; ============================================================
;  Boot sector for HONEY RUN (track 0, sector 0 -> $0800)
;
;  The Disk II controller ROM loads this sector and jumps to
;  $0801.  Its sector-read routine at $Cn5C is then reused:
;  it reads sector $3D of track $41 into page $27, bumps both,
;  and repeats until $3D reaches the count stored at $0800,
;  then jumps to $0801 again.  So this code only has to set the
;  count to 16, step the head from track to track, and re-enter
;  the ROM once per track.
;
;  LOAD / LOADEND are supplied by build.py.
; ============================================================
        .include "../build/boot_equ.s"

HT      = $FD                   ; current half-track

        .org $0800
        .byte 1                 ; sectors for the ROM to load at first
boot:   lda $27
        cmp #$09                ; first entry: ROM has just loaded $0800
        bne b_next
        txa                     ; X = slot * 16
        lsr
        lsr
        lsr
        lsr
        ora #$C0
        sta b_jmp+2             ; address of the ROM read routine
        lda #16
        sta $0800               ; read whole tracks from now on
        lda #>LOAD
        sta $27                 ; rest of track 0 (sectors 1-15)
        lda #0
        sta HT
        beq b_read
b_next: lda $27
        cmp #>LOADEND
        bcs b_done
        jsr b_half              ; step in one track
        jsr b_half
        inc $41
        lda #0
        sta $3D
b_read: ldx $2B
b_jmp:  jmp $C65C
b_done: jmp LOAD

b_half: inc HT
        lda HT
        and #3
        asl
        ora $2B
        tax
        lda $C081,x             ; next phase on
        lda #$56
        jsr $FCA8               ; monitor WAIT, about 20 ms
        ldx HT
        dex
        txa
        and #3
        asl
        ora $2B
        tax
        lda $C080,x             ; previous phase off
        lda #$56
        jmp $FCA8
