#!/usr/bin/env bash
# MORNING STEP (you run this; it asks you to accept Google's Android SDK licences - I never accept them for you).
#   bash ~/src/ultronlink/morning-setup.sh          then, to build:   bash ~/src/ultronlink/build.sh
set -e
export JAVA_HOME="$HOME/Android/jdk17" ANDROID_HOME="$HOME/Android/Sdk" ANDROID_SDK_ROOT="$HOME/Android/Sdk"
SM="$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"
echo "== 1/2 Android SDK licences (read them, answer y to accept)"; "$SM" --licenses
echo "== 2/2 installing platform 37 + build tools + platform-tools"; "$SM" "platforms;android-37" "build-tools;37.0.0" "platform-tools"
echo "done. Now: bash ~/src/ultronlink/build.sh"
