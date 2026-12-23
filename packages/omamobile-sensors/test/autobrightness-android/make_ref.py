# SPDX-License-Identifier: MIT
import re, os, sys
A, O = sys.argv[1], sys.argv[2]
rd = lambda n: open(f'{A}/{n}', encoding='utf-8').read()
def wr(p, t):
    p = f'{O}/{p}'; os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', encoding='utf-8', newline='\n').write(t)
def block(src, start):
    """Text from the line where @start matches to its closing brace."""
    ms = list(re.finditer(start, src)); assert len(ms) == 1, (start, len(ms))
    i = src.rfind('\n', 0, ms[0].start()) + 1; j = src.index('{', ms[0].end() - 1); d = 0
    clean = re.sub(r'//[^\n]*|"(?:\\.|[^"\\\n])*"', lambda m: ' ' * len(m.group()), src)
    for k in range(clean.index('{', ms[0].end() - 1), len(src)):
        d += (clean[k] == '{') - (clean[k] == '}')
        if d == 0: return src[i:k + 1] + '\n'
abc, bms, hl, ra = rd('AutomaticBrightnessController.java'), rd('BrightnessMappingStrategy.java'), rd('config_HysteresisLevels.java'), rd('RampAnimator.java')
# stubs
wr('android/util/FloatProperty.java', 'package android.util; public abstract class FloatProperty<T> { public FloatProperty(String n){} public abstract void setValue(T o, float v); public Float get(T o){return 0f;} }')
wr('android/util/Slog.java', 'package android.util; public class Slog { public static int d(String a,String b){return 0;} public static int w(String a,String b){return 0;} public static int e(String a,String b){return 0;} }')
wr('android/util/Pair.java', 'package android.util; public class Pair<F,S> { public final F first; public final S second; public Pair(F f,S s){first=f;second=s;} public static <A,B> Pair<A,B> create(A a,B b){return new Pair<>(a,b);} }')
wr('android/animation/ValueAnimator.java', 'package android.animation; public class ValueAnimator { public static float getDurationScale(){return 1f;} }')
wr('android/graphics/Rect.java', 'package android.graphics; public class Rect { public int left,right,top,bottom; public Rect(){} public Rect(int a,int b,int c,int d){} public int width(){return 0;} public int height(){return 0;} public int centerX(){return 0;} public int centerY(){return 0;} public void set(int a,int b,int c,int d){} public void offset(int a,int b){} public boolean isEmpty(){return true;} public void scale(float f){} }')
wr('android/compat/annotation/UnsupportedAppUsage.java', 'package android.compat.annotation; public @interface UnsupportedAppUsage { int maxTargetSdk() default 0; long trackingBug() default 0; String publicAlternatives() default ""; }')
wr('android/util/MathUtils.java', re.sub(r'(?m)^import android\.(?!compat|graphics).*\n|^@android.*\n', '', rd('MathUtils.java')))
wr('android/util/Spline.java', re.sub(r'(?m)^import (android\.annotation|com\.android).*\n|^@\w+.*\n', '', rd('Spline.java')))
wr('com/android/internal/display/BrightnessUtils.java', rd('BU.java'))
# the real classes, without what loads their settings or draws
h = hl[:hl.index('public static HysteresisLevels loadAmbientBrightnessConfig')]
h = h[:h.rfind('}') + 1] + '\n}\n'
h = re.sub(r'(?m)^import (?!java\.).*\n|^\s*@VisibleForTesting.*\n', '', h).replace('DebugUtils.isDebuggable(TAG)', 'false')
wr('com/android/server/display/config/HysteresisLevels.java', h.replace('package com.android.server.display.config;', 'package com.android.server.display.config;\nimport android.util.*;'))
i = ra.index('static class DualRampAnimator'); wr('com/android/server/display/RampAnimator.java', ra[:i].replace('import android.view.Choreographer;\n', '') + '}\n')
meth = ''.join(block(abc, p) for p in (
  r'private void applyLightSensorMeasurement\(', r'private void setAmbientLux\(', r'private float calculateAmbientLux\(', r'private float calculateWeight\(',
  r'private float weightIntegral\(', r'private long nextAmbientLightBrighteningTransition\(', r'private long nextAmbientLightDarkeningTransition\(',
  r'private void updateAmbientLux\(\)', r'private void updateAmbientLux\(long time\)', r'private long convertToUptime\(', r'private void updateAutoBrightness\(',
  r'private static final class AmbientLightRingBuffer', r'interface Clock'))
maps = ''.join(block(bms, p) for p in (r'private Pair<float\[\], float\[\]> insertControlPoint\(', r'private int findInsertionPoint\(', r'private void smoothCurve\(',
  r'private float permissibleRatio\(', r'protected float inferAutoBrightnessAdjustment\(', r'protected Pair<float\[\], float\[\]> getAdjustedCurve\('))
maps = re.sub(r'(?m)^\s*PLOG[^;]*;\n', '', maps)
ph = block(bms, r'static class PhysicalMappingStrategy extends BrightnessMappingStrategy')
phy = ''.join(block(ph, p) for p in (r'private void computeNitsBrightnessSplines\(', r'private void computeSpline\(', r'private float getUnadjustedBrightness\(', r'public void addUserDataPoint\('))
phy = re.sub(r'(?s)PLOG\.start.*?;', ';', phy)
phy = re.sub(r'(?s)\n\s*if \(mPreviousBrightnessSplines\.size.*?\n        }\n', '\n        }\n', phy)
xml = rd('config.xml')
consts = ''.join(re.findall(r'(?m)^    private static final float (?:LUX_GRAD_SMOOTHING|MAX_GRAD|MIN_PERMISSABLE_INCREASE).*\n', bms)) + ''.join(re.findall(r'(?m)^    private static final long AMBIENT_LIGHT_PREDICTION_TIME_MILLIS.*\n', abc))
sh = rd('shusky.xml')
arr = lambda n: re.findall(r'<item>\s*([\d.]+)\s*</item>', re.search(rf'<(?:integer-)?array name="{n}">(.*?)</', sh.replace('</item>', '\x01').replace('</', '\x02').replace('\x01', '</item>').replace('\x02', '\x02'), re.S).group(1) if False else sh[sh.index(f'name="{n}">'):].split('array>')[0])
fl = lambda v, k=1.0: '{' + ','.join(f'{float(x) / k!r}f' for x in v) + '}'
lv, bt, dt = arr('config_ambientThresholdLevels'), arr('config_ambientBrighteningThresholds'), arr('config_ambientDarkeningThresholds')
al, an = arr('config_autoBrightnessLevels'), arr('config_autoBrightnessDisplayValuesNits')
assert (len(lv), len(bt), len(dt), len(al), len(an)) == (26, 27, 27, 27, 28)
wr('com/android/server/display/Ref.java', f'''package com.android.server.display;
import android.util.*; import java.util.*; import com.android.server.display.config.HysteresisLevels;
public class Ref {{
  static final String TAG = "ref"; boolean mLoggingEnabled = false; static final float INVALID_LUX = -1;
{consts}
  static class PowerManager {{ static final float BRIGHTNESS_INVALID_FLOAT = Float.NaN; }}
  static class BrightnessSynchronizer {{ static boolean floatEquals(float a, float b) {{ return a == b || (Float.isNaN(a) && Float.isNaN(b)) || Math.abs(a - b) < 0.0001f; }} }}
  static class TimeUtils {{ static String formatUptime(long t) {{ return ""; }} }}
  static final int MSG_UPDATE_AMBIENT_LUX = 1;
  class Handler {{ long at = -1; void sendEmptyMessageAtTime(int m, long t) {{ at = t; }} }}
  Handler mHandler = new Handler(); long now;
  Clock mClock = new Clock() {{ public long uptimeMillis() {{ return now; }} public long getSensorEventScaleTime() {{ return now; }} }};
  int mNormalLightSensorRate = 250, mAmbientLightHorizonLong = 5000, mAmbientLightHorizonShort = 50, mWeightingIntercept = 5000, mRecentLightSamples, mLightSensorWarmUpTimeConfig = 0;
  long mBrighteningLightDebounceConfig = 1000, mDarkeningLightDebounceConfig = 4000, mBrighteningLightDebounceConfigIdle, mDarkeningLightDebounceConfigIdle, mLightSensorEnableTime, mLastObservedLuxTime;
  float mLastObservedLux, mAmbientLux, mPreThresholdLux, mSlowAmbientLux, mFastAmbientLux, mAmbientBrighteningThreshold, mAmbientDarkeningThreshold, mScreenBrighteningThreshold, mScreenDarkeningThreshold;
  float mScreenAutoBrightness = Float.NaN, mRawScreenAutoBrightness = Float.NaN, mPreThresholdBrightness = Float.NaN; boolean mAmbientLuxValid; String mForegroundAppPackageName; int mForegroundAppCategory;
  boolean isInIdleMode() {{ return false; }}
  class Rng {{ void onAmbientLuxChange(float l) {{}} }} Rng mBrightnessRangeController = new Rng();
  class Stm {{ void maybeReset(float l) {{}} }} Stm mShortTermModel = new Stm();
  class Cb {{ void updateBrightness() {{ animate(); }} }} Cb mCallbacks = new Cb();
  class Mapper {{ float getBrightness(float lux, String p, int c) {{ return mAdjustedNitsToBrightnessSpline.interpolate(mBrightnessSpline.interpolate(lux)); }} }} Mapper mCurrentBrightnessMapper = new Mapper();
  float clampScreenBrightness(float v) {{ return MathUtils.constrain(v, 0f, 0.63f); }}
  static float[] lvl() {{ float[] a = {fl(lv)}; float[] r = new float[a.length + 1]; System.arraycopy(a, 0, r, 1, a.length); return r; }}
  HysteresisLevels mAmbientBrightnessThresholds = new HysteresisLevels(new float[]{fl(bt, 10)}, new float[]{fl(dt, 10)}, lvl(), lvl(), 0f, 10f);
  HysteresisLevels mScreenBrightnessThresholds = new HysteresisLevels(new float[]{{10f}}, new float[]{{20f}}, new float[]{{0f}}, new float[]{{0f}}, 0f, 0f);
  HysteresisLevels mAmbientBrightnessThresholdsIdle, mScreenBrightnessThresholdsIdle;
  AmbientLightRingBuffer mAmbientLightRingBuffer = new AmbientLightRingBuffer(250, 5000, mClock);
{meth}
  // mapping
  float[] mBrightness = {{0f, 0.63f, 1f}}, mNits = {{2f, 1000f, 1600f}}; float mMaxGamma = 1.05f, mAutoBrightnessAdjustment = 0, mUserLux = -1, mUserBrightness = Float.NaN;
  Spline mNitsToBrightnessSpline, mBrightnessToNitsSpline, mAdjustedNitsToBrightnessSpline, mBrightnessToAdjustedNitsSpline, mBrightnessSpline;
  static float[] luxs() {{ float[] a = {fl(al)}; float[] r = new float[a.length + 1]; System.arraycopy(a, 0, r, 1, a.length); return r; }}
  class Cfg {{ Pair<float[], float[]> getCurve() {{ return Pair.create(luxs(), new float[]{fl(an)}); }} }} Cfg mConfig = new Cfg();
{maps}
{phy}
  // DisplayPowerController: which pace, and the animation
  float shown; boolean applied;
  RampAnimator<Ref> ramp = new RampAnimator<>(this, new FloatProperty<Ref>("b") {{ public void setValue(Ref o, float v) {{ shown = v; }} }}, () -> now * 1000000L);
  void animate() {{
    boolean slow = applied; applied = true; float v = mScreenAutoBrightness;
    if (v != shown) ramp.setAnimationTarget(v, slow ? 0.05f : 0.7047244f, false);
  }}
  public static void main(String[] a) throws Exception {{
    Scanner in = new Scanner(new java.io.BufferedInputStream(System.in)); in.useLocale(Locale.ROOT); StringBuilder out = new StringBuilder(); Ref r = null; long end = 0;
    while (in.hasNext()) {{
      String c = in.next();
      if (c.equals("new")) {{ r = new Ref(); r.computeNitsBrightnessSplines(r.mNits); r.mAdjustedNitsToBrightnessSpline = r.mNitsToBrightnessSpline; r.mBrightnessToAdjustedNitsSpline = r.mBrightnessToNitsSpline; r.computeSpline();
        r.ramp.setAnimationTimeLimits(2000, 0); r.ramp.setAnimationTarget(in.nextFloat(), 0f, false); out.append("new\\n"); }}
      else if (c.equals("tick")) {{ r.now = in.nextLong(); float lux = in.nextFloat();
        if (lux >= 0) {{ r.mHandler.at = -1; r.applyLightSensorMeasurement(r.now, lux); r.updateAmbientLux(r.now); }}
        if (r.mHandler.at >= 0 && r.now >= r.mHandler.at) {{ r.mHandler.at = -1; r.updateAmbientLux(); }}
        if (r.ramp.isAnimating()) r.ramp.performNextAnimationStep(r.now * 1000000L);
        out.append(r.mAmbientLux).append(' ').append(r.mScreenAutoBrightness).append(' ').append(r.shown).append('\\n'); }}
      else if (c.equals("hand")) {{ r.addUserDataPoint(in.nextFloat(), in.nextFloat()); out.append("hand\\n"); }}
      else if (c.equals("map")) out.append(r.mCurrentBrightnessMapper.getBrightness(in.nextFloat(), null, 0)).append('\\n');
      else if (c.equals("th")) {{ float l = in.nextFloat(); out.append(r.mAmbientBrightnessThresholds.getBrighteningThreshold(l)).append(' ').append(r.mAmbientBrightnessThresholds.getDarkeningThreshold(l)).append('\\n'); }}
    }}
    System.out.print(out);
  }}
}}
''')
