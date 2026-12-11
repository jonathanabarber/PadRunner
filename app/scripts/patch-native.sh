#!/usr/bin/env bash
# Adds what PadRunner needs to the generated native projects. Safe to run more than once.
# Usage: bash scripts/patch-native.sh [android|ios|all]
set -euo pipefail
cd "$(dirname "$0")/.."
TARGET="${1:-all}"

if [[ "$TARGET" == "android" || "$TARGET" == "all" ]] && [[ -d android ]]; then
python3 - <<'PY'
import re
p = 'android/app/src/main/AndroidManifest.xml'
s = open(p, encoding='utf8').read()
if 'ACCESS_FINE_LOCATION' not in s:
    s = s.replace('</manifest>', '''
    <!-- PadRunner: your position on the map, arrival check-ins, drive times -->
    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
    <uses-feature android:name="android.hardware.location.gps" android:required="false" />
    <!-- Receipt photos -->
    <uses-permission android:name="android.permission.CAMERA" />
    <uses-feature android:name="android.hardware.camera" android:required="false" />
</manifest>''')
if 'android:screenOrientation' not in s:
    s = re.sub(r'(<activity\b)', r'\1 android:screenOrientation="portrait"', s, count=1)
open(p, 'w', encoding='utf8').write(s)

g = 'android/app/build.gradle'
b = open(g, encoding='utf8').read()
if 'CM_KEYSTORE_PATH' not in b:
    b = b.replace('    buildTypes {', '''    signingConfigs {
        release {
            if (System.getenv("CM_KEYSTORE_PATH")) {
                storeFile file(System.getenv("CM_KEYSTORE_PATH"))
                storePassword System.getenv("CM_KEYSTORE_PASSWORD")
                keyAlias System.getenv("CM_KEY_ALIAS")
                keyPassword System.getenv("CM_KEY_PASSWORD")
            }
        }
    }
    buildTypes {''', 1)
    b = re.sub(r'(buildTypes\s*\{\s*release\s*\{)', r'\1\n            signingConfig signingConfigs.release', b, count=1)
b = re.sub(r'versionCode \d+', 'versionCode (System.getenv("BUILD_NUMBER") ? (System.getenv("BUILD_NUMBER") as Integer) + 1 : 1)', b, count=1)
open(g, 'w', encoding='utf8').write(b)

vs = 'android/variables.gradle'
v = open(vs, encoding='utf8').read()
v = re.sub(r'minSdkVersion\s*=\s*\d+', 'minSdkVersion = 24', v)
v = re.sub(r'compileSdkVersion\s*=\s*\d+', 'compileSdkVersion = 36', v)
v = re.sub(r'targetSdkVersion\s*=\s*\d+', 'targetSdkVersion = 36', v)
open(vs, 'w', encoding='utf8').write(v)
PY
fi

if [[ "$TARGET" == "ios" || "$TARGET" == "all" ]] && [[ -d ios ]]; then
python3 - <<'PY'
import plistlib
p = 'ios/App/App/Info.plist'
d = plistlib.load(open(p, 'rb'))
d['NSLocationWhenInUseUsageDescription'] = 'PadRunner shows where you are on the map, how far each well is, and logs arrivals.'
d['NSCameraUsageDescription'] = 'Take photos of fuel receipts for your drive log.'
d['NSPhotoLibraryUsageDescription'] = 'Attach receipt photos to your drive log.'
d['UISupportedInterfaceOrientations'] = ['UIInterfaceOrientationPortrait']
plistlib.dump(d, open(p, 'wb'))
PY
fi
