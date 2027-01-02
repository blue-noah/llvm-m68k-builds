# llvm-m68k-builds

Builds of `llc`, LLVM's code generator, with only the backend for the Motorola 68000 family and our changes to it, for Linux x86-64 and for Macs with Apple silicon. They are made for HiraHira, a game for the Amiga written in Rust. What they are for, how to use them and what each patch does: [blue-noah.github.io/llvm-m68k-builds](https://blue-noah.github.io/llvm-m68k-builds/).

This repository is not affiliated with the LLVM or Rust projects. The patches have not been proposed to LLVM.

## How to use it with Rust

rustc does not need to be recompiled: its nightly knows the 68000, and only the last step, from LLVM's bitcode to machine code, needs the changes.

1. Compile with the nightly below and `-C save-temps`, which leaves the module's bitcode after LTO and that of compiler_builtins.
2. Compile the bitcode with this llc and the options that rustc gives its own LLVM, for example `llc -O2 -mcpu=M68020 -filetype=obj -relocation-model=static -function-sections -data-sections -trap-unreachable -no-trap-after-noreturn`.

With the original llc this chain gives the same code as rustc, function by function.

## What a release has

One archive for each system, and `SHA256SUMS`. In the archive's folder: `bin/llc`, the patches it was built with, this README and the license. llc is a Release build with assertions.

## The base

- **Rust:** `nightly-2026-12-14`, that is rustc 1.102.0-nightly (a27f10be2 2026-12-13).
- **LLVM:** 23.1.7, the nightly's: commit `bd7951a39a64ff0079af1bdbe48711edb39b059f` of `rust-lang/llvm-project`, branch `rustc/23.1-2026-07-22`.

For another nightly, look up its commit (`rustc +nightly-... -vV` gives the LLVM version, the `src/llvm-project` submodule of `rust-lang/rust` gives the commit) and apply the patches again.

## The patches

Thirty-five changes, in `patches/`. The first eight and 0022 are fixes; the others make the code faster on the 68020 and later, where the backend wrote what the 68000 would need or worse. "The game" is HiraHira.

| Patch | Error | New test |
| --- | --- | --- |
| `0001` | A copy between registers ends up between the compare and the branch: the `move` to a data register writes N and Z, and the branch reads the wrong flags. COPY does not declare that it writes CCR, so any pass after register allocation can put it there | `copy-preserves-ccr.mir`, `Control/copy-between-compare-and-branch.ll`; corrected the expectations of `Atomics/rmw.ll`, which contained the same error |
| `0002` | `0xFFFF` loaded into an address register with `movea.w`, which sign-extends it | `Data/load-imm.ll` |
| `0003` | `divu.l` and `divs.l` encoded with Dr = 0: with the quotient outside d0, the CPU writes the remainder to d0. The assembler text is right, the object is not | `MC/M68k/Arith/Classes/MxDiMu.s` |
| `0004` | The address of a stack object plus a register becomes the address of the object: the index is lost. It hit compiler-builtins `memcpy` with unaligned sources | `Data/frame-index-plus-register.ll` |
| `0005` | `(select (x == 0), y, -1)` becomes an OR with a mask taken from the carry of `cmp x, 1`, and the mask was made with `subx d,d`. SUBX reads X, but CMP and TST do not write it: the mask came from the carry left by an earlier addition. It hit `u32::try_from(u64).unwrap_or(u32::MAX)` in the game. Now it is `scs` plus `ext`, which read C | `Control/setcc-carry-after-cmp.ll` |
| `0006` | The pass that merges the MOVEMs on the stack put a register in the slot below the chain if it was lower than the highest register of the chain, not lower than all of them: with d2 at 4(sp) and d6 at 8(sp), d5 at 0(sp) became `movem.l %d2/%d5-%d6,(0,%sp)`, which writes d2 at 0 and d5 at 4. In the game the intuition.library base was reloaded from the slot of another value | two new cases in `CollapseMOVEM.mir` |
| `0007` | An i32 `store` of a zero-extended i16 load became a memory-to-memory `move.l`: the MOVE mm patterns accept any non-indexed load, and `isSafeStoreLoad` only looked at the chains. The `move.l` reads the two bytes after the i16 and, big-endian, puts the i16 in the high half. In the game the pair's angle, 256 in a table of i16, came back as 0x01000000: the turning flower stayed out of its column while the pair came down. Now the fold is refused if the load extends | `Data/store-of-extending-load.ll` |
| `0008` | `and.l #65535, %aN` and `ext.l %aN`, which do not exist: ANDI and EXT work only on data registers, and the encoder silently writes the data register with the same number, so the object and its disassembly look right. The pseudos that widen an i16 to i32, `MOVZXd32d16` and `MOVSXd32d16`, had an XR32 destination, so the register allocator could give them an address register, and their expansion after allocation puts the AND or the EXT on the destination. The address kept the high half of what was in the register, and the data register with the same number had its own high half rewritten. It was in the game, and in compiler-builtins in the `f16` and complex number functions. Now both pseudos have a DR32 destination, like the 8-bit ones: a value wanted in an address register is copied there after the widening. The machine verifier rejected the old code too | `Data/extend-i16-into-address-register.ll`; corrected the expectations of `register-spills.ll`, which contained the same error |
| `0009` | Not an error: the backend had no ADDQ, SUBQ or TST. Adding 1 to 8 was ADDI, 6 bytes for a long, a comparison with zero CMPI #0, and a pointer stepped by 4 went to a data register and back, as ADD32di was preferred to LEA. Now a plain add of −8 to 8 is ADDQ or SUBQ, in an address register too; an add or subtract whose flags are read is ADDQ or SUBQ of the same sign on a data register; a comparison with zero is TST | `Arith/add-sub-quick.ll`, `MC/M68k/Arith/Classes/MxQuick.s` |
| `0010` | Not an error: every comparison was a SUB, as X86 does, and the SUB was never turned back into a CMP when the difference was not read, so two live registers were compared with a MOVE to a scratch register and a SUB. Now it is CMP, except when a SETCC of the carry is turned back into the carry of an ADDX or SUBX: those read X, which CMP does not write. `combineADDX` and `combineSUBX` no longer take the flags of a CMP as a carry | `Control/cmp-without-sub.ll` |
| `0011` | Not an error: a comparison of two registers wanted a data register on the right, so a pointer compared with the end of its loop was copied to a data register and back each turn. Now CMPA.L when the right register is an address register, through the pseudo `CMP32xr`, expanded after register allocation | `Control/cmp-without-sub.ll`, `MC/M68k/Arith/Classes/MxQuick.s` |
| `0012` | Not an error: spills and reloads are MOVEM, which leaves the flags alone, and every one the collapser did not merge stayed a MOVEM.L of one register, 4 bytes and on the 68020 about twice the cycles of a MOVE.L. A new pass after the collapser, only when optimising, makes it MOVE.L where every path from it writes CCR before reading it, and always for a reload into an address register (MOVEA writes no flag) | `demote-movem.mir`; the pass added to `pipeline.ll` |
| `0013` | Not an error: SREM and UREM of i32 were calls to `__modsi3` and `__umodsi3`, which divide bit by bit, also on the 68020, where DIVS.L and DIVU.L are there. Now from the 68020 a remainder is a division, a multiplication and a subtraction | `Arith/rem-68020.ll` |
| `0014` | Not an error: an address with a constant offset beyond the 8 bits of `(d8,An,Xn)` became a MOVE of the offset into a data register and an indexed access, `move.l #10672,%d1` and `(0,%a2,%d1)`, 1 668 times in the game, where `(d16,An)` takes it in the instruction. Now SelectARII leaves such an address to ARID | `Data/constant-offset-displacement.ll` |
| `0015` | Not an error: a zero-extension after register allocation was a MOVE and an `and.l #255` or `#65535`, 6 bytes and an AND, 1 885 in the game. Now it is `moveq #0` and the move of the byte or word, also for a load, unless the destination is the source or an address operand | `Data/zext-moveq.ll` |
| `0016` | Not an error: 0012 left the single-register MOVEM.W of spills and reloads alone, 1 118 in the game. Now they are MOVE.W where the flags are dead, also for a byte register | `demote-movem-word.mir` |
| `0017` | Not an error: 0001 saves CCR around a copy between a flag setter and its reader, 384 times in the game. Now the copy goes before the setter when nothing in between reads or writes its registers, and CCR is saved only when it cannot | `copy-before-compare.mir` |
| `0018` | Not an error: constants were not rematerialised, so a constant kept across a loop was spilled and reloaded. Now MOVI is rematerialisable; where CCR is live a pseudo that keeps it is put there, moved before the flag setter when it can be, else with CCR saved around it | `Alloc/remat-constant.ll`, `remat-constant-keep-ccr.mir` |
| `0019` | Not an error: an add of −1 to −8 whose flags were read was ADDI, as SUBQ #1 and ADDQ #−1 differ in C, X and V: `add.l #-1,%d2` and `bne`. Now it is SUBQ or ADDQ when only EQ, NE, MI or PL read the flags | `Arith/add-sub-quick-zn.ll` |
| `0020` | Not an error: the backend had no SWAP or CLR, so a shift by 16 was `moveq #16` and a shift by register. Now it is SWAP and CLR.W, or SWAP and EXT.L, and for 17 to 24 the same and a shift by the rest | `Arith/shift-by-16.ll`, `MC/M68k/ShiftRotate/swap-clr.s` |
| `0021` | Not an error: an add of a constant to a long was ADD32di, which wants a data register, so a pointer stepped by more than 8 went to a data register and back, `move.l %a1,%d0`, `add.l #32,%d0` and `move.l %d0,%a1`, 198 times in the game. Now a plain add of a constant is the pseudo `ADD32xi`, which takes either kind of register and after register allocation becomes ADDI.L, LEA (d16,An),An or ADDA.L | `Arith/add-address-constant.ll` |
| `0022` | `umul.with.overflow` and `smul.with.overflow` of i8 and i16 never reported an overflow: the flag was V after a MULU or MULS of two words, which always clears it. In Rust `checked_mul`, `overflowing_mul` and `saturating_mul` of `u8`, `i8`, `u16` and `i16` were wrong. Now the product is a long, compared with the extension of its low part. The game does not use them | `Arith/mul-with-overflow-i8-i16.ll` |
| `0023` | Not an error: a store of zero was a MOVE of an immediate. From the 68020, where CLR does not read the memory first, it is CLR, 2 or 4 bytes shorter | `Data/clear-memory.ll` |
| `0024` | Not an error: a shift left by one was LSL, 4 cycles on the 68020. Now it is ADD of the register to itself, 2 cycles | `Arith/shl-by-one.ll` |
| `0025` | Not an error: the prologue and the epilogue moved the stack pointer with SUBA.L and ADDA.L, 6 bytes each. Now SUBQ and ADDQ up to 8 bytes, and LEA (d16,%sp),%sp up to 32 KB | `Alloc/stack-adjustment.ll` |
| `0026` | Not an error: a bool used as a condition went through a NEG. Now its byte is tested | `Control/branch-on-bool.ll` |
| `0027` | Not an error: the index of an address was shifted before the access. From the 68020 the address scales it by 2, 4 or 8, `(d8,An,Xn*4)`; the assembler reads and encodes the scale too | `Data/scaled-index.ll`, `Data/scaled-index-of-global.ll`, `MC/M68k/Data/scaled-index.s` |
| `0028` | Not an error: the optimizer did not know the addressing modes, and prepared pointers and offsets that needed instructions of their own. Now `isLegalAddressingMode` describes them | `Data/addressing-modes-in-loops.ll` |
| `0029` | Not an error: a word or a long of alignment 1 was read and written a byte at a time. From the 68020 an odd address is allowed, and it is one access | `Data/misaligned-access.ll` |
| `0030` | Not an error: the high half of a product was a call to `__muldi3`, also to divide by a constant, and a quotient and its remainder took a division and a multiplication. From the 68020 they are `mulu.l Dh:Dl` and one `divul.l`; the 68060, which traps on a 64-bit product, keeps the call. MULU.W and DIVU.W take the place of the long ones when the values are known to fit, and a multiplication by a constant is up to three shifts and adds | `Arith/mul-div-68020.ll`, `MC/M68k/Arith/Classes/MxDiMuLong.s` |
| `0031` | Not an error: a word compared with a constant was widened to a long, as x86 wants. Now it stays a word, and a long known to be an extended byte or word is compared as one | `Control/narrow-compare.ll` |
| `0032` | Not an error: BFEXTU, BFEXTS and BFFFO were not used. Now they are a shift and a mask, a shift by more than 8 and CTLZ; on the 68040 and the 68060, slower at the first two, only CTLZ. AND, OR and EOR of a long with a constant that changes only its low word are on the word | `Bits/bit-field.ll`, `Bits/bit-field-encoding.ll`, `Arith/logic-low-word.ll` |
| `0033` | Not an error: a pass at the end, only when optimising, rewrites instructions next to each other now that it is known which registers are free: operations on memory, MOVE from memory to memory, long immediates through MOVEQ, SUBQ for a comparison, EXG instead of saving CCR around a copy, EXTB.L, and no TST after an instruction that has set the same flags | `peephole.ll`, `peephole.mir`; the pass added to `pipeline.ll` |
| `0034` | Not an error: LLVM did not know which instructions load and store a spilled register, so it kept reloads in loops and stores of values already on the stack. A spilled byte had the register class of a word, which the machine verifier refuses | `PR57660.ll` regenerated |
| `0035` | Not an error: a spilled register was always loaded before the instruction that reads it, and took another register. Now ADD, SUB, AND, OR, CMP, MOVE and the extensions read it on the stack, and ADD, SUB, AND, OR, ADDQ and SUBQ with the result in the same slot are done there | `fold-spilled-registers.ll`, `Arith/Classes/MxCMP_RM.s` in `MC/M68k` |

0001 saves CCR on the stack around the copy, with `move.w %ccr,-(%sp)` and `move.w (%sp)+,%ccr`, only if CCR is live after the copy and the destination is a data register. It is the simplest fix that is right in every case: making COPY declare that it writes CCR would touch all of codegen, and moving the copy is not always possible. It costs 2 instructions where it is needed: in the game, 384 times, many of them in loops. Since 0017 the copy goes before the flag setter when nothing in between touches its registers, and 142 saves are left; since 0018 a constant rematerialised there goes before the setter too, or keeps CCR the same way: 118 in all with 0021. Since 0033 most of the rest are an EXG with a free register.

Every new test fails with the nightly's LLVM and passes with the patches; the autogenerated tests whose code 0009–0021 and 0023–0035 change are regenerated with `update_llc_test_checks.py`, and those of 0001 and 0004–0006 keep their cases (since 0018 the IR test of 0001 no longer needs the save; its MIR test still does). With the patches all 212 backend tests pass (`CodeGen/M68k`, `MC/M68k`, `MC/Disassembler/M68k`), the new ones included.

With 0022–0033 the game's own code goes from 261,622 to 233,308 bytes, 11% less, and the whole compiler-builtins from 280,776 to 227,886, 19% less, at `-O3` for the 68020. The patches were also checked with random functions: the code for the 68020, 68030, 68040 and 68060, run on an emulated processor, gives the same results as the same functions compiled for the computer. The emulator does not run the 68040 and 68060 models correctly, so their code ran on its 68020. That is how the error of 0022 was found.

0034 and 0035 are not in a release yet. They take the game's code, in a newer version of it, from 224,714 to 216,086 bytes, 4% less. Its speed on the stock A1200 does not change measurably: 1,157 skipped fields against 1,175, within the difference between two runs.

The 68000 and the 68010 are not a goal: their code stays right as far as LLVM's tests say, but nothing here is tuned for them.

HiraHira's build fails if llc's assembly still has an instruction of that kind: a script looks in the text, the only place where it shows, for `and`, `or`, `eor`, `not`, `neg`, `ext`, `clr`, `swap`, the shifts and rotations, the multiplications and the divisions with an address register as their destination.

Another one, seen on 15 December 2026 in the game and not fixed: with the small code model, rustc's, instruction selection stops with `Cannot select: store` on an in-memory add at a PC-relative address, `x[1] += y` with `x` static. The 68000 never writes to a PC-relative address, and the backend tries to merge the load, the add and the store into an `add.l` to memory. It is rustc that stops, not `llc`, which uses the large model and goes through the address register. The minimal case:

```llvm
@total = internal global [4 x i32] zeroinitializer, align 2

define void @bump(i32 %x) {
  %p = getelementptr inbounds i8, ptr @total, i32 4
  %v = load i32, ptr %p, align 2
  %s = add i32 %v, %x
  store i32 %s, ptr %p, align 2
  ret void
}
```

`llc -mtriple=m68k -mcpu=M68030 -relocation-model=static -code-model=small` stops; with `-code-model=large` it gives `move.l #total,%a0` and `add.l`/`move.l` with `(4,%a0)`. The game has no statics that are added to like this; in the measurement probes it is worked around by passing the address through `core::hint::black_box`. Seen again on 15 December 2026, compiling for the 68020: a plain store is enough, `x[8] = y`, that is `store i32 %y, ptr getelementptr inbounds (i8, ptr @x, i32 32)`. The load from the same address becomes `move.l (x+32,%pc)`, the store finds no pattern; at the address `x` without an offset the backend goes through an address register and it works. The 68000 and the 68020 behave the same way. A patch should forbid the PC-relative form as a destination in the patterns that read and write memory; it would also help rustc, which these patches do not touch.

## How to change a patch or make a release

1. `./build.sh <folder>` downloads the sources, applies the patches, builds llc and the test tools, runs the backend's tests and packs llc. It needs zsh, git, a C++ compiler, CMake, Ninja and Python 3, and 4 GB of space; the first time it takes about 12 minutes on a Mac with an M4, download included. `<folder>/build/bin/llc` can be used at once.
2. Open a pull request with the patch, its test inside it, its row in the table above and its link in `docs/index.html`, and run `./patches_page.py`, which writes the table on the site (it needs [uv](https://docs.astral.sh/uv/)). CI checks the site, builds llc on both systems and runs the tests.
3. After the merge, push a tag on `main`: LLVM's version and a revision, as in `23.1.7-r1`. CI builds again and publishes the release.

## License

The [Apache License 2.0 with LLVM exceptions](LICENSE.TXT), LLVM's own, for the patches and for the files of this repository. The files of LLVM that the patches change are those named in them.
