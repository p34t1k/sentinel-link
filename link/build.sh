#!/usr/bin/env bash
# Builds the debug APK of the UltronLink fork (needs morning-setup.sh done once). Output path printed at the end.
set -e
export JAVA_HOME="$HOME/Android/jdk17" ANDROID_HOME="$HOME/Android/Sdk" ANDROID_SDK_ROOT="$HOME/Android/Sdk"
cd "$HOME/src/ultronlink/kdeconnect-android"
./gradlew --no-daemon assembleDebug "$@"
find . -name '*.apk' -newer build.gradle.kts -path '*outputs*' | head
