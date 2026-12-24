fn main() {
    for f in ["src/rt.mm", "shaders/shared.h"] { println!("cargo:rerun-if-changed={f}") }
    std::env::set_var("MACOSX_DEPLOYMENT_TARGET", "26.0");
    cc::Build::new().cpp(true).file("src/rt.mm").flag("-fobjc-arc").flag("-std=c++17").flag("-Wno-unused-parameter").flag("-Wno-missing-field-initializers").compile("rt");
    for f in ["Metal", "MetalFX", "QuartzCore", "AppKit", "Foundation"] { println!("cargo:rustc-link-lib=framework={f}") }
}
