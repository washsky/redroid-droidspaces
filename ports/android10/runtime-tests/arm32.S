.syntax unified
.arm
.global _start
.text
_start:
 mov r7, #20
 svc #0
 cmp r0, #0
 ble fail
 mov r0, #38
 mov r1, #5
 mov r2, #0
 movw r7, #281
 svc #0
 cmn r0, #1
 bne fail
 mov r0, #1
 adr r1, msg
 mov r2, #9
 mov r7, #4
 svc #0
 mov r0, #0
 b done
fail:
 mov r0, #1
done:
 mov r7, #1
 svc #0
msg:
 .ascii "ARM32_OK\n"
