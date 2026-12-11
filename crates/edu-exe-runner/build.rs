// Deepin 23.1 is Debian 12 based (glibc 2.36), but GitHub's ubuntu-latest
// runner links against glibc 2.39. Statically link ONLY the final CLI binary
// so it runs on the ISO. A global crt-static rustflag would also apply to
// proc-macros (serde_derive), which cannot be built as static dylibs.
fn main() {
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux") {
        // -bins keeps cargo test/bench harnesses dynamically linked (a static
        // PIE test binary segfaults on Ubuntu); -no-pie avoids the broken
        // static-PIE combination for the final CLI binary.
        println!("cargo:rustc-link-arg-bins=-static");
        println!("cargo:rustc-link-arg-bins=-no-pie");
    }
}
