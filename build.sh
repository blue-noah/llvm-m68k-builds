#!/bin/zsh
# Builds llc with only the m68k backend and the patches of this folder, runs the backend's tests and
# packs it.
#
#   ./build.sh <folder>
#
# The sources and the build stay in <folder>/src and <folder>/build, and another run builds only what
# changed: llc is <folder>/build/bin/llc. The archive is <folder>/llvm-m68k-<version>-<host>.tar.xz.
set -eu

# rust-lang/llvm-project, branch rustc/23.1-2026-07-22: the LLVM of Rust's nightly-2026-12-14.
version=23.1.7
commit=bd7951a39a64ff0079af1bdbe48711edb39b059f
case $(uname -sm) in
    "Darwin arm64") host=aarch64-apple-darwin ;;
    "Linux x86_64") host=x86_64-unknown-linux-gnu ;;
    *)
        print -u2 "build.sh: only for a Mac with Apple silicon or Linux x86-64"
        exit 1
        ;;
esac

here=${0:A:h}
folder=${1:?usage: build.sh <folder>}
folder=${folder:A}
source=$folder/src
build=$folder/build
mkdir -p $folder

if [[ ! -d $source/.git ]]; then
    git init -q $source
    git -C $source remote add origin https://github.com/rust-lang/llvm-project.git
fi
git -C $source fetch -q --depth 1 origin $commit
git -C $source checkout -q --force $commit
git -C $source clean -qfd
git -C $source apply $here/patches/*.patch

cmake -S $source/llvm -B $build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DLLVM_ENABLE_ASSERTIONS=ON \
    -DLLVM_TARGETS_TO_BUILD= \
    -DLLVM_EXPERIMENTAL_TARGETS_TO_BUILD=M68k \
    -DLLVM_INCLUDE_BENCHMARKS=OFF \
    -DLLVM_INCLUDE_EXAMPLES=OFF \
    -DLLVM_INCLUDE_DOCS=OFF \
    -DLLVM_ENABLE_ZLIB=OFF \
    -DLLVM_ENABLE_ZSTD=OFF \
    -DLLVM_ENABLE_LIBXML2=OFF \
    -DLLVM_ENABLE_BINDINGS=OFF
ninja -C $build llc llvm-mc llvm-objdump llvm-config llvm-readobj llvm-readelf FileCheck not count
$build/bin/llvm-lit -s $source/llvm/test/CodeGen/M68k $source/llvm/test/MC/M68k \
    $source/llvm/test/MC/Disassembler/M68k

name=llvm-m68k-$version-$host
out=$folder/$name
rm -rf $out
mkdir -p $out/bin
cp $build/bin/llc $out/bin/
cp -R $here/{LICENSE.TXT,README.md,patches} $out/
tar -C $folder -cf - $name | xz -6 -T0 > $folder/$name.tar.xz
rm -rf $out
print "$folder/$name.tar.xz"
