#!/bin/zsh
# Unpacks an archive of build.sh into a new folder and compiles check/check.ll with it: the code must
# have the instructions that only our patches write.
#
#   ./check.sh <archive>
set -eu

archive=${1:?usage: check.sh <archive>}
here=${0:A:h}
folder=$(mktemp -d)
trap 'rm -rf $folder' EXIT
tar -xJf $archive -C $folder
llc=$folder/${${archive:t}%.tar.xz}/bin/llc

$llc --version
$llc -O2 -mtriple=m68k -mcpu=M68020 -o $folder/check.s $here/check/check.ll
cat $folder/check.s
grep -q "addq.l" $folder/check.s
grep -q "divul\|divu.l" $folder/check.s
$llc -O2 -mtriple=m68k -mcpu=M68020 -filetype=obj -o $folder/check.o $here/check/check.ll
print "${archive:t}: the 68020 compiles"
