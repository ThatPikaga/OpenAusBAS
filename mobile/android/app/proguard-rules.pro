# OpenAusBAS — R8 / ProGuard rules for the release APK.
#
# The google_mlkit_text_recognition plugin can drive Chinese, Devanagari,
# Japanese and Korean recognisers as well as Latin. We only ever ask for the
# Latin script (which is bundled), so those script-specific option classes are
# optional at runtime and missing from the dependency graph. R8 refuses to
# finish until it is told that is expected.
-dontwarn com.google.mlkit.vision.text.chinese.**
-dontwarn com.google.mlkit.vision.text.devanagari.**
-dontwarn com.google.mlkit.vision.text.japanese.**
-dontwarn com.google.mlkit.vision.text.korean.**

# ML Kit loads its models and option classes by name from the plugin bridge.
-keep class com.google.mlkit.vision.text.latin.** { *; }
-keep class com.google.mlkit.vision.text.TextRecognizer** { *; }
-keep class com.google_mlkit_text_recognition.** { *; }

# Keep the Flutter embedding entry points.
-keep class io.flutter.embedding.** { *; }
-dontwarn io.flutter.embedding.**
