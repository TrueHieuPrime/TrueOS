// Deepin 23.1 is Debian 12 based (glibc 2.36), but GitHub's ubuntu-latest
// runner links against glibc 2.39. Statically link ONLY the final CLI binary
// so it runs on the ISO. A global crt-static rustflag would also apply to
// proc-macros (serde_derive), which cannot be built as static dylibs.
fn main() {
    let target_os = std::env::var("CARGO_CFG_TARGET_OS").unwrap_or_default();
    let profile = std::env::var("PROFILE").unwrap_or_default();

    // Only the shipped release CLI is static. `cargo test` builds test harnesses
    // from the same bin target in the debug profile; a static test harness
    // segfaults on Ubuntu, so leave debug/test artifacts dynamically linked.
    if target_os == "linux" && profile == "release" {
        println!("cargo:rustc-link-arg-bins=-static");
        println!("cargo:rustc-link-arg-bins=-no-pie");
    }
}
