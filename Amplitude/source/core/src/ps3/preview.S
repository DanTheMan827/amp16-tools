/* r3 is the current track. Return its tick in r4 and resume at cmpw r4,r28.
 * The displaced branch already clobbered LR. All live loop state is in
 * nonvolatile registers. Reserve the PPU caller frame for compiled C. */
.text
.globl hook
hook:
    stdu 1,-160(1)
    bl last_event_tick
    mr 4,3
    addi 1,1,160
    ba 0x000c162c
