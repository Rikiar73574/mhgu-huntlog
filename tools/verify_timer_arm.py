#!/usr/bin/env python3
"""Execute owned MHGU ARM timer routines in isolated memory (no running-game writes).
Usage: python verify_timer_arm.py GAME_EXEFS_MAIN RECOMP_TOOLS
Requires lz4 and unicorn. Neither game code nor snapshots are distributed.
"""
import sys,struct
sys.path.insert(0,sys.argv[2])
from nso import Nso
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM
from unicorn.arm_const import *
n=Nso(sys.argv[1]);u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.ctl_set_cpu_model(UC_CPU_ARM_MAX)
u.mem_map(0,n.size);u.mem_write(0,bytes(n.image))
u.mem_map(0x10000000,0x40000);u.mem_map(0x11000000,0x10000);u.mem_map(0x20000000,0x1000)
u.reg_write(UC_ARM_REG_C1_C0_2,0xf00000);u.reg_write(UC_ARM_REG_FPEXC,1<<30)
P=0x10010000;S=0x10030000;V=0x10000000;STOP=0x20000000
word=lambda a,v:u.mem_write(a,struct.pack('<I',v))
fword=lambda a,v:u.mem_write(a,struct.pack('<f',v))
get=lambda a:struct.unpack('<f',u.mem_read(a,4))[0]
def call(pc,r0,r1=0,value=0):
 u.reg_write(UC_ARM_REG_SP,0x11008000);u.reg_write(UC_ARM_REG_LR,STOP)
 u.reg_write(UC_ARM_REG_R0,r0);u.reg_write(UC_ARM_REG_R1,r1)
 u.reg_write(UC_ARM_REG_S0,struct.unpack('<I',struct.pack('<f',value))[0])
 u.emu_start(pc,STOP,count=10000)
 assert u.reg_read(UC_ARM_REG_PC)==STOP
word(P,V);word(V+0x3ac,STOP);word(P+0x1428,S)
call(0x2a6dc0,P,value=36000.0);assert get(P+0x287c)==36000.0
call(0x2a6d84,P,value=36000.0);assert get(P+0x2880)==36000.0
call(0xc0908,P);assert get(S+0x1c4)==36000.0
# Actual game updater subtracts actor frame step times the supplied multiplier.
fword(P+0x1c,60.0)
for a,multiplier in [(P+0x287c,1.5),(P+0x2880,1.0),(S+0x1c4,1.0)]:
 call(0x53aa84,P,a,multiplier);assert get(a)==36000.0-60.0*multiplier
 fword(a,0.5);call(0x53aa84,P,a,multiplier);assert get(a)==0.0
# Refresh overwrites the remaining value rather than accumulating it.
call(0x2a6dc0,P,value=36000.0);assert get(P+0x287c)==36000.0
# The five elemental-blight fields use the same native frame countdown.
for offset in (0x28ec,0x28f4,0x28f8,0x28fc,0x2900):
 fword(P+offset,1200.0);call(0x53aa84,P,P+offset,1.0);assert get(P+offset)==1140.0
 fword(P+offset,0.5);call(0x53aa84,P,P+offset,1.0);assert get(P+offset)==0.0
# Stench's native icon predicate, frame countdown and cure function.
for frames in (5400.0,60.1,0.5,0.0):
 fword(P+0x28dc,frames)
 u.reg_write(UC_ARM_REG_R4,P);u.reg_write(UC_ARM_REG_R6,0)
 u.reg_write(UC_ARM_REG_SP,0x11008000)
 u.emu_start(0x29f350,0x29f370,count=100)
 assert bool(u.reg_read(UC_ARM_REG_R6)&0x800)==(frames>0)
 call(0x53aa84,P,P+0x28dc,1.0);assert abs(get(P+0x28dc)-max(0.0,frames-60.0))<0.001,(frames,get(P+0x28dc))
fword(P+0x28dc,5400.0);call(0x2f54f8,P);assert get(P+0x28dc)==0.0
call(0x2f5508,P);assert u.reg_read(UC_ARM_REG_R0)==0
# Snowman: native icon entry, flag predicate, actual updater and cure.
entry=bytes(n.image[0x16395b0+6*16:0x16395b0+7*16])
assert entry[0]==0 and entry[3]==0x15 and struct.unpack_from('<II',entry,8)==(0x80,0)
for active in (0,1):
 word(P+0x2924,active)
 u.reg_write(UC_ARM_REG_R1,active);u.reg_write(UC_ARM_REG_R0,0)
 u.reg_write(UC_ARM_REG_R6,0)
 u.emu_start(0x29f1ac,0x29f1f0,count=100)
 assert bool(u.reg_read(UC_ARM_REG_R6)&0x80)==bool(active)
for frames in (1800.0,60.1,0.5,0.0):
 fword(P+0x2928,frames)
 u.reg_write(UC_ARM_REG_R4,P);u.reg_write(UC_ARM_REG_S16,0x3f800000)
 u.emu_start(0x29d284,0x29d298,count=100)
 assert abs(get(P+0x2928)-max(0.0,frames-60.0))<0.001
fword(P+0x2928,1800.0)
u.reg_write(UC_ARM_REG_R4,P);u.reg_write(UC_ARM_REG_R5,0)
u.emu_start(0x2f540c,0x2f5448,count=100)
assert get(P+0x2928)==0.0
# Bubble: the real cycling HUD entry combines three flags for one timer.
entry=bytes(n.image[0x16395b0+18*16:0x16395b0+19*16])
assert entry[0]==0 and struct.unpack_from('<II',entry,8)==(0x200000,6)
for variant,low,high in [(0,0x200000,0),(1,0,2),(2,0,4)]:
 word(P+0x2940,1);word(P+0x2960,variant)
 u.reg_write(UC_ARM_REG_R4,P);u.reg_write(UC_ARM_REG_R6,0);u.reg_write(UC_ARM_REG_R7,0)
 u.emu_start(0x29f27c,0x29f2e0,count=100)
 assert (u.reg_read(UC_ARM_REG_R6),u.reg_read(UC_ARM_REG_R7))==(low,high)
fword(P+0x2944,2400.0);call(0x53aa84,P,P+0x2944,1.0);assert get(P+0x2944)==2340.0
fword(P+0x2944,0.5);call(0x53aa84,P,P+0x2944,1.0);assert get(P+0x2944)==0.0
fword(P+0x2944,2400.0);word(P+0x2940,1)
u.reg_write(UC_ARM_REG_R4,P);u.reg_write(UC_ARM_REG_R5,0)
u.emu_start(0x2f540c,0x2f5474,count=100)
assert get(P+0x2944)==0.0 and struct.unpack('<I',u.mem_read(P+0x2940,4))[0]==0
# Execute the separate full-state receive block. These fields are NOT in
# ordinary netEmAction updates; this alone cannot prove live guest buildup.
packet=V+0x8000
for values in ((60,25,100),(0,0,0)):
 for offset,value in zip((0x44,0x46,0x4a),values):u.mem_write(packet+offset,struct.pack('<H',value))
 u.reg_write(UC_ARM_REG_R4,P);u.reg_write(UC_ARM_REG_R5,packet)
 u.emu_start(0xcc9d0,0xcca9c,count=100)
 assert u.reg_read(UC_ARM_REG_PC)==0xcca9c
 assert tuple(struct.unpack('<H',u.mem_read(S+offset,2))[0] for offset in (0x5d76,0x5d82,0x5d9a))==values
print('Actual ARM routines passed: drink/paint setters and decay, elemental timers, Stench, Snowman and Bubble icons/countdowns/cures, full-state KO/exhaust/mount decode and reset')
