; ADDQ comes from patch 0009, the remainder with a division from 0013.
define i32 @next(i32 %x) {
  %y = add i32 %x, 1
  ret i32 %y
}

define i32 @remainder(i32 %x, i32 %y) {
  %r = urem i32 %x, %y
  ret i32 %r
}
