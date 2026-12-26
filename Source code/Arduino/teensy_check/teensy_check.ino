// teensy_check.ino - the first sketch on a Teensy 4.1, and the smallest one
// that says it works.
//
// Flashed by `tests > manual tests > test teensy > flash firmware`, and
// asked by that test's `start`. Nothing else is wired to the Teensy for
// this: it sits on the adapter plate on the backplane, and the USB lead is
// the only thing that talks to it.
//
// Pins driven: the on-board LED (pin 13), and the five tone pins, which
// the adapter's translators (U1, U2, powered from the Teensy's own USB 5 V)
// carry to the backplane's yellow TONE 1-TONE 5 LEDs. The tone pins are
// held low except while `l` asks for them, driven steady (no tone): with
// no voice card fitted that lights an LED and nothing else; a fitted card
// passes the step on to its body as a click at most. Only `t` (firmware
// 11) sounds a pitch on one.
//
// Since firmware 3, also each body's NeoPixel line (through the adapter's
// translators and the backplane's 330R) and the eleven photosensor inputs
// (each through the backplane's 100 K / 150 K divider): enough to check a
// newly plugged body's NeoPixels and light sensor before firmware 5
// exists. They are only ever lit dim white, one body at a time, and go
// dark by themselves. Firmware 4 adds `d <n>`: one body's data line held
// high, so it can be metered from the Teensy to the strip's DIN (a lone
// first pixel lit green is a strip that gets noise and no data).
//
// Firmware 6 sends the NeoPixel bits itself (sendStrip) instead of through
// Adafruit_NeoPixel's show(), which on a Teensy 4 holds a "0" high for only
// 250 ns (a 16 MHz Mega: 312 ns). Behind the backplane's 330R a body's long
// cable rounds the edges enough to eat that: on the bench, 2026-12-01, a
// strip past about 1.5 m lit its first pixel only, while the Mega had run
// the same harness for years. T0H_NS / T1H_NS sit mid-spec for both the
// SK6812 (300 +-150 / 600 +-150 ns) and the WS2812B (400 / 800 +-150 ns).
// The library still holds the pixel buffer.
//
// Firmware 8 adds `p m`: both males at once, each one's body line and his
// up-ring on the bar (the second line his male static board carries), for
// `test males together`. The up-rings are driven by net, male1's then
// male2's; colloquy_of_mobiles.ino drives them crossed and nobody has said
// which is right (AS_BUILT.md section 5), which `p m` lighting all four
// lines together leaves aside.
//
// Firmware 9 adds `p a <f> <m>`: one female and one male lit together,
// the male's up-ring on the bar with him, for `test bar origin`: with the
// bar at its origin, the pair it brings face to face there is lit, so a
// person can see they are and that nothing on the bar is wound up.
// Firmware 10 holds that pair lit for PAIR_HOLD_MS, not PIXEL_HOLD_MS: it
// is lit before the bar is turned by hand, and stays lit while it is.
//
// Firmware 11 adds `t <n>`: body n's pitch (SPEAKER_HZ, the audio table's)
// as a square on its tone pin for SPEAKER_MS, then silence. The first
// sound out of the tone pins: with no voice card, a jumper across the
// slot's pins 1 and 3 takes the square straight to the body's line, so a
// speaker is heard before the cards are soldered. Only one slot sounds at
// a time, and `l` silences it.
//
// Firmware 12 adds `m <n>`: body n's microphone, raw, with no analyser
// (sol2's analyser slot is empty): MIC_SAMPLES reads of its mic direct
// pin (MIC_PINS, the adapter's copper: 4.7 K series, 1 M to AGND, 1 nF)
// paced at MIC_RATE_HZ, sent back in one line with the microseconds
// between the first read and the last, so the host knows the real rate.
// The capture holds the loop for MIC_SAMPLES / MIC_RATE_HZ (100 ms); a
// tone `t` is sounding keeps sounding (tone() runs on interrupts), which
// is the point: `test teensy > record female1's microphone` plays her
// voice and listens to it.
//
// Firmware 13 adds `t <n> <hz>`: any pitch from SWEEP_MIN_HZ to
// SWEEP_MAX_HZ on slot n's tone pin, for SPEAKER_MS, as `t <n>` does its
// body's own. For `test male speakers`, which steps a male's voice through
// the band the microphones can hear and draws what female2's hears of it.
//
// Firmware 14 adds `n <n> <hz> <bits>`, a male's light pattern sung: slot
// n sounds hz for each `1` of bits, PATTERN_BIT_MS a bit, from the start
// of every PATTERN_CYCLE_MS, silent the rest (light_pattern_timing.py: TJ's
// 200 ms bits, 2 s burst, every 4.35 s; the silence frames the message).
// It repeats until `n 0` (or any `t`/`l`), at most PATTERN_HOLD_MS. The
// square is toggled from its own IntervalTimer, so a capture holding the
// loop does not move a bit's edge. And `m <n> <count>`: a shorter capture
// (from 2 reads), so a listener can take several in one bit. For `test
// sound patterns`: male1 sings, female2's microphone hears, the host reads
// the pattern as a female reads light and lights her when it does.
//
// Board: Teensy 4.1, USB Type "Serial", CPU speed 600 MHz (the defaults).
//
// One line in, one line out, over USB serial (the baud rate is ignored -
// it is USB, not a UART):
//
//   ?          -> teensy_check firmware=2 board=teensy41 f_cpu=600000000
//                 uptime_ms=12345 temp_c=41.3 led=heartbeat tone_leds=off
//   e <text>   -> e <text>          (echo: the round-trip check)
//   b          -> blink fast        (the LED flickers for BLINK_FAST_MS,
//                                    for a person to look at)
//   l          -> tone leds         (TONE 1 to TONE 5 light one at a time,
//                                    TONE_STEP_MS each, then all five for
//                                    TONE_ALL_MS, then dark)
//   l <n>      -> tone led <n>      (TONE n alone, steady for TONE_HOLD_MS,
//                                    so its test pin can be metered)
//   l 0        -> tone leds off
//   p <n>      -> pixels <n>        (every pixel on body n's NeoPixel
//                                    line dim white, for PIXEL_HOLD_MS,
//                                    then dark; any other body's go dark)
//   p <n> <k>  -> pixel <n> <k>     (pixel k of body n alone, 1 nearest
//                                    the lead, for PIXEL_HOLD_MS: does
//                                    the data get past pixel 1?)
//   p f        -> pixels females    (every pixel of the three females
//                                    together, dim white, for
//                                    PIXEL_HOLD_MS; a host blinks them by
//                                    sending p f and p 0 in turn)
//   p m        -> pixels males      (every pixel of both males together,
//                                    body lines and bar up-rings, dim
//                                    white, for PIXEL_HOLD_MS)
//   p a <f> <m> -> pixels pair <f> <m> (female f's line, 1-3, and male
//                                    m's, 4-5, with his up-ring on the bar,
//                                    dim white, for PAIR_HOLD_MS)
//   t <n>      -> tone <n> <hz>     (body n's pitch on slot n's tone pin
//                                    for SPEAKER_MS, then silence)
//   t <n> <hz> -> tone <n> <hz>     (any pitch, SWEEP_MIN_HZ to
//                                    SWEEP_MAX_HZ, on slot n, SPEAKER_MS)
//   t 0        -> tone off
//   n <n> <hz> <bits> -> pattern <n> <hz> <bits> (bits, 1 to
//                                    PATTERN_MAX_BITS of 0/1, sung on slot n
//                                    at hz, PATTERN_BIT_MS a bit, once every
//                                    PATTERN_CYCLE_MS, for PATTERN_HOLD_MS)
//   n 0        -> pattern off
//   m <n>      -> mic <n> <count> <us> <v1> ... (body n's microphone pin,
//                                    <count> raw 10-bit reads of 3.3 V,
//                                    the first to the last <us> apart)
//   m <n> <count> -> the same, <count> reads (2 to MIC_SAMPLES)
//   p 0       -> pixels off        (and any data line held, low)
//   d <n>      -> data <n> high     (body n's data line held high for
//                                    DATA_HOLD_MS, for a meter; then low)
//   s          -> sensors <a> <b> ... (the eleven photosensor pins, in
//                                    SENSOR_PINS order, raw 10-bit counts
//                                    of 3.3 V at the pin)
//   anything else -> error commands: ? | e <text> | b | l [0-5] | t [0-5] [hz] | n [0-5] [hz] [bits] | m [1-5] [count] | p [0-5|f|m] [k] | p a <f> <m> | d [1-5] | s
//
// No greeting on boot: a Teensy does not reboot when its port is opened
// (no DTR reset, unlike a Mega), so a greeting would be missed every time.
// The host asks with `?` instead.
//
// Between commands the LED blinks slowly (HEARTBEAT_MS on, HEARTBEAT_MS
// off): a Teensy blinking like that is running this sketch.

#if !defined(__IMXRT1062__)
#error "teensy_check is for a Teensy 4.x (i.MX RT1062). Pick Tools > Board > Teensy 4.1."
#endif

#include <Adafruit_NeoPixel.h>

#define FIRMWARE_VERSION 14
#define BOARD_NAME "teensy41"
#define LED_PIN 13
#define HEARTBEAT_MS 500
#define BLINK_FAST_MS 5000
#define BLINK_FAST_PERIOD_MS 50
#define TONE_STEP_MS 1000
#define TONE_ALL_MS 2000
#define TONE_HOLD_MS 30000
#define LINE_LENGTH 256

// The tone pin of each voice slot, slot 1 first (body order: female1,
// female2, female3, male1, male2). From the adapter's copper; the test
// holds this line to `shields_pinout.connections()`.
static const uint8_t TONE_PINS[] = {2, 4, 5, 6, 28};
#define TONE_SLOTS (sizeof(TONE_PINS) / sizeof(TONE_PINS[0]))

// Each body's pitch, slot order, from `drivers/audio.py` (Thomas's five);
// the test holds this line to it. `t <n>` sounds one for SPEAKER_MS.
static const uint16_t SPEAKER_HZ[] = {1000, 2500, 6250, 160, 400};
#define SPEAKER_MS 3000
// `t <n> <hz>`: up to half the microphones' MIC_RATE_HZ, the most a
// capture can say anything about.
#define SWEEP_MIN_HZ 20
#define SWEEP_MAX_HZ 10000
// `n`: a male's pattern on a voice, on TJ's clock (the test holds these to
// light_pattern_timing.py). Patterns are 10 bits; room for a longer one.
#define PATTERN_BIT_MS 200
#define PATTERN_CYCLE_MS 4350
#define PATTERN_HOLD_MS 120000
#define PATTERN_MAX_BITS 16

// Each body's raw microphone (mic direct), body order. From the adapter's
// copper; the test holds this line to `shields_pinout.connections()`.
static const uint8_t MIC_PINS[] = {14, 15, 16, 17, 18};
#define MIC_BODIES (sizeof(MIC_PINS) / sizeof(MIC_PINS[0]))
// 20 kHz is over twice female3's 6.25 kHz; 2000 reads make 10 Hz bins,
// on which all five pitches fall exactly (160, 400, 1000, 2500, 6250).
#define MIC_RATE_HZ 20000
#define MIC_SAMPLES 2000

// Each body's NeoPixel line, body order, and how many pixels hang on it
// (colloquy_of_mobiles.ino: FEMALE_NUM_PIXELS, NUMBER_OF_PIXEL_IN_MALE_BODY,
// all NEO_GRBW). The males' bar rings are not driven here. Pins from the
// adapter's copper; the test holds them to `shields_pinout.connections()`.
static const uint8_t PIXEL_PINS[] = {7, 8, 9, 10, 11};
static const uint16_t PIXEL_COUNTS[] = {50, 50, 50, 40, 40};
#define PIXEL_BODIES (sizeof(PIXEL_PINS) / sizeof(PIXEL_PINS[0]))
#define PIXEL_HOLD_MS 10000
// `p a`: long enough to turn the bar by hand to the pair it lights.
#define PAIR_HOLD_MS 300000
// Bodies 1 to FEMALE_BODIES are the females (`p f`), the rest the males
// (`p m`).
#define FEMALE_BODIES 3
// The males' up-rings on the bar, by net: male1's, then male2's
// (colloquy_of_mobiles.ino: 24 pixels each, NEO_GRBW). Pins from the
// adapter's copper; the test holds them to `shields_pinout.connections()`.
static const uint8_t BAR_RING_PINS[] = {29, 12};
static const uint16_t BAR_RING_COUNTS[] = {24, 24};
#define BAR_RINGS (sizeof(BAR_RING_PINS) / sizeof(BAR_RING_PINS[0]))
#define DATA_HOLD_MS 30000
// The white channel only, out of 255: enough to see every pixel, little
// enough that fifty of them on the rack's 5 V draw a fraction of an amp.
#define PIXEL_LEVEL 32
// One NeoPixel bit: high for T0H_NS ("0") or T1H_NS ("1"), BIT_NS in all
// (800 kHz). LATCH_US low after a frame latches it (SK6812 asks 80 us).
#define T0H_NS 350
#define T1H_NS 700
#define BIT_NS 1250
#define LATCH_US 300

// The photosensor pins: female1-3, then male1 A-D, then male2 A-D. Held to
// `shields_pinout.connections()` by the test as well.
static const uint8_t SENSOR_PINS[] = {19, 20, 21, 22, 23, 24, 25, 26, 27, 38, 39};
#define SENSORS (sizeof(SENSOR_PINS) / sizeof(SENSOR_PINS[0]))

// The die temperature, from the core's tempmon.c (C linkage there).
extern "C" float tempmonGetTemp(void);

static char line[LINE_LENGTH];
static size_t lineLength = 0;
static unsigned long blinkFastUntil = 0;

// What the tone LEDs are doing: off, the chase, or one slot held.
enum ToneMode { TONES_OFF, TONES_CHASE, TONES_HOLD };
static ToneMode toneMode = TONES_OFF;
static unsigned long toneStartedAt = 0;
static unsigned toneHeld = 0;  // 1..TONE_SLOTS while TONES_HOLD
static unsigned speaking = 0;  // 1..TONE_SLOTS while `t` sounds a slot
static unsigned long speakingAt = 0;

// `n`: the pattern sounding, written before the timer starts and only read
// by its interrupt.
static IntervalTimer patternTimer;
static unsigned patterning = 0;  // 1..TONE_SLOTS while `n` sings a slot
static uint8_t patternPin = 0;
static char patternBits[PATTERN_MAX_BITS + 1];
static unsigned patternLength = 0;
static volatile unsigned long patternStartedAt = 0;
static volatile bool patternHigh = false;

// Half a period of the pattern's pitch: the square's next edge, if the bit
// now is a 1; held low through a 0 and through the silence.
static void patternTick() {
  unsigned long into = (millis() - patternStartedAt) % PATTERN_CYCLE_MS;
  unsigned bit = into / PATTERN_BIT_MS;
  bool sounding = bit < patternLength && patternBits[bit] == '1';
  patternHigh = sounding ? !patternHigh : false;
  digitalWriteFast(patternPin, patternHigh ? HIGH : LOW);
}

static void stopPattern() {
  if (patterning != 0) {
    patternTimer.end();
    digitalWrite(patternPin, LOW);
    patternHigh = false;
    patterning = 0;
  }
}

static Adafruit_NeoPixel strips[PIXEL_BODIES] = {
  Adafruit_NeoPixel(PIXEL_COUNTS[0], PIXEL_PINS[0], NEO_GRBW + NEO_KHZ800),
  Adafruit_NeoPixel(PIXEL_COUNTS[1], PIXEL_PINS[1], NEO_GRBW + NEO_KHZ800),
  Adafruit_NeoPixel(PIXEL_COUNTS[2], PIXEL_PINS[2], NEO_GRBW + NEO_KHZ800),
  Adafruit_NeoPixel(PIXEL_COUNTS[3], PIXEL_PINS[3], NEO_GRBW + NEO_KHZ800),
  Adafruit_NeoPixel(PIXEL_COUNTS[4], PIXEL_PINS[4], NEO_GRBW + NEO_KHZ800),
};
static Adafruit_NeoPixel barRings[BAR_RINGS] = {
  Adafruit_NeoPixel(BAR_RING_COUNTS[0], BAR_RING_PINS[0], NEO_GRBW + NEO_KHZ800),
  Adafruit_NeoPixel(BAR_RING_COUNTS[1], BAR_RING_PINS[1], NEO_GRBW + NEO_KHZ800),
};
static unsigned pixelsLit = 0;  // 1..PIXEL_BODIES while a ring is lit
static unsigned long pixelsLitAt = 0;
static bool femalesLit = false;  // while `p f` holds the three females lit
static bool malesLit = false;  // while `p m` holds both males lit
static unsigned pairFemale = 0;  // 1..FEMALE_BODIES while `p a` holds a pair lit
static unsigned pairMale = 0;  // FEMALE_BODIES+1..PIXEL_BODIES, with pairFemale
static unsigned dataHeld = 0;  // 1..PIXEL_BODIES while a data line is held high
static unsigned long dataHeldAt = 0;

static void releaseData() {
  if (dataHeld != 0) {
    digitalWrite(PIXEL_PINS[dataHeld - 1], LOW);
    dataHeld = 0;
  }
}

// Adafruit_NeoPixel's Teensy 4 loop, with this sketch's pulse widths
// (see the header). Cycle counts from the CPU clock actually running.
static void sendStrip(Adafruit_NeoPixel &strip, uint8_t pin) {
  const uint8_t *p = strip.getPixels();
  const uint8_t *end = p + strip.numPixels() * 4;  // NEO_GRBW: 4 bytes
  const uint32_t perUs = F_CPU_ACTUAL / 1000000;
  const uint32_t t0h = T0H_NS * perUs / 1000;
  const uint32_t t1h = T1H_NS * perUs / 1000;
  const uint32_t bit = BIT_NS * perUs / 1000;
  volatile uint32_t *set = portSetRegister(pin);
  volatile uint32_t *clr = portClearRegister(pin);
  const uint32_t msk = digitalPinToBitMask(pin);

  ARM_DEMCR |= ARM_DEMCR_TRCENA;
  ARM_DWT_CTRL |= ARM_DWT_CTRL_CYCCNTENA;
  noInterrupts();
  uint32_t cyc = ARM_DWT_CYCCNT - bit;
  while (p < end) {
    uint8_t pix = *p++;
    for (uint8_t mask = 0x80; mask; mask >>= 1) {
      while (ARM_DWT_CYCCNT - cyc < bit) {
      }
      cyc = ARM_DWT_CYCCNT;
      *set = msk;
      const uint32_t high = (pix & mask) ? t1h : t0h;
      while (ARM_DWT_CYCCNT - cyc < high) {
      }
      *clr = msk;
    }
  }
  while (ARM_DWT_CYCCNT - cyc < bit) {
  }
  interrupts();
  delayMicroseconds(LATCH_US);
}

static void showStrip(Adafruit_NeoPixel &strip, uint8_t pin, bool lit) {
  for (uint16_t i = 0; i < strip.numPixels(); i++) {
    strip.setPixelColor(i, 0, 0, 0, lit ? PIXEL_LEVEL : 0);
  }
  sendStrip(strip, pin);
}

static void showBody(unsigned body, bool lit) {
  showStrip(strips[body - 1], PIXEL_PINS[body - 1], lit);
}

// Both males, body lines and bar up-rings.
static void showMales(bool lit) {
  for (unsigned body = FEMALE_BODIES + 1; body <= PIXEL_BODIES; body++) {
    showBody(body, lit);
  }
  for (unsigned i = 0; i < BAR_RINGS; i++) {
    showStrip(barRings[i], BAR_RING_PINS[i], lit);
  }
}

// One female and one male, his up-ring on the bar with him.
static void showPair(unsigned female, unsigned male, bool lit) {
  showBody(female, lit);
  showBody(male, lit);
  unsigned ring = male - FEMALE_BODIES - 1;
  showStrip(barRings[ring], BAR_RING_PINS[ring], lit);
}

static void pixelsOff();

// Pixel k (1 = the one nearest the lead) of body n alone, dim white; the
// rest of the line written dark. False if k is not on that line.
static bool onlyPixel(unsigned body, int k) {
  Adafruit_NeoPixel &strip = strips[body - 1];
  if (k < 1 || k > (int)strip.numPixels()) {
    return false;
  }
  pixelsOff();
  for (uint16_t i = 0; i < strip.numPixels(); i++) {
    strip.setPixelColor(i, 0, 0, 0, (int)i == k - 1 ? PIXEL_LEVEL : 0);
  }
  sendStrip(strip, PIXEL_PINS[body - 1]);
  pixelsLit = body;
  pixelsLitAt = millis();
  return true;
}

static void pixelsOff() {
  releaseData();
  if (pixelsLit != 0) {
    showBody(pixelsLit, false);
    pixelsLit = 0;
  }
  if (femalesLit) {
    for (unsigned body = 1; body <= FEMALE_BODIES; body++) {
      showBody(body, false);
    }
    femalesLit = false;
  }
  if (malesLit) {
    showMales(false);
    malesLit = false;
  }
  if (pairFemale != 0) {
    showPair(pairFemale, pairMale, false);
    pairFemale = 0;
    pairMale = 0;
  }
}

void setup() {
  pinMode(LED_PIN, OUTPUT);
  for (unsigned i = 0; i < TONE_SLOTS; i++) {
    pinMode(TONE_PINS[i], OUTPUT);
    digitalWrite(TONE_PINS[i], LOW);
  }
  // Every ring written dark once: whatever a ring held from before is
  // cleared, and a ring that lights here is lit by this sketch.
  for (unsigned i = 0; i < PIXEL_BODIES; i++) {
    strips[i].begin();
    showBody(i + 1, false);
  }
  for (unsigned i = 0; i < BAR_RINGS; i++) {
    barRings[i].begin();
    showStrip(barRings[i], BAR_RING_PINS[i], false);
  }
  analogReadResolution(10);
  Serial.begin(115200);
}

static void reportStatus() {
  Serial.print("teensy_check firmware=");
  Serial.print(FIRMWARE_VERSION);
  Serial.print(" board=");
  Serial.print(BOARD_NAME);
  Serial.print(" f_cpu=");
  Serial.print(F_CPU_ACTUAL);
  Serial.print(" uptime_ms=");
  Serial.print(millis());
  Serial.print(" temp_c=");
  Serial.print(tempmonGetTemp(), 1);
  Serial.print(" led=");
  Serial.print(millis() < blinkFastUntil ? "fast" : "heartbeat");
  Serial.print(" tone_leds=");
  if (toneMode == TONES_CHASE) {
    Serial.print("chase");
  } else if (toneMode == TONES_HOLD) {
    Serial.print(toneHeld);
  } else {
    Serial.print("off");
  }
  Serial.print(" speaker=");
  if (speaking != 0) {
    Serial.print(speaking);
  } else {
    Serial.print("off");
  }
  Serial.print(" pattern=");
  if (patterning != 0) {
    Serial.print(patterning);
  } else {
    Serial.print("off");
  }
  Serial.print(" pixels=");
  if (femalesLit) {
    Serial.println("females");
  } else if (malesLit) {
    Serial.println("males");
  } else if (pairFemale != 0) {
    Serial.print("pair-");
    Serial.print(pairFemale);
    Serial.print('-');
    Serial.println(pairMale);
  } else if (pixelsLit != 0) {
    Serial.println(pixelsLit);
  } else {
    Serial.println("off");
  }
}

static void reportSensors() {
  Serial.print("sensors");
  for (unsigned i = 0; i < SENSORS; i++) {
    Serial.print(' ');
    Serial.print(analogRead(SENSOR_PINS[i]));
  }
  Serial.println();
}

// `m <n> [count]`: one capture of body n's microphone, paced by micros().
static void reportMicrophone(unsigned body, unsigned count) {
  static uint16_t samples[MIC_SAMPLES];
  const uint8_t pin = MIC_PINS[body - 1];
  const uint32_t period = 1000000UL / MIC_RATE_HZ;
  uint32_t next = micros();
  uint32_t first = next;
  uint32_t last = next;
  for (unsigned i = 0; i < count; i++) {
    while ((int32_t)(micros() - next) < 0) {
    }
    if (i == 0) {
      first = micros();
    }
    last = micros();
    samples[i] = analogRead(pin);
    next += period;
  }
  Serial.print("mic ");
  Serial.print(body);
  Serial.print(' ');
  Serial.print(count);
  Serial.print(' ');
  Serial.print(last - first);
  for (unsigned i = 0; i < count; i++) {
    Serial.print(' ');
    Serial.print(samples[i]);
  }
  Serial.println();
}

// Whatever `t` or `n` is sounding, silenced; its pin back to the tone LEDs.
static void stopSpeaking() {
  stopPattern();
  if (speaking != 0) {
    noTone(TONE_PINS[speaking - 1]);
    digitalWrite(TONE_PINS[speaking - 1], LOW);
    speaking = 0;
  }
}

// `n <slot> <hz> <bits>`, from <hz>: sing it, or false (nothing changed) if
// the pitch or the bits are not ones it takes.
static bool startPattern(unsigned slot, const char *args) {
  int hz = atoi(args);
  const char *bits = strchr(args, ' ');
  if (hz < SWEEP_MIN_HZ || hz > SWEEP_MAX_HZ || bits == NULL) {
    return false;
  }
  bits++;
  size_t length = strlen(bits);
  if (length < 1 || length > PATTERN_MAX_BITS || strspn(bits, "01") != length) {
    return false;
  }
  stopSpeaking();
  toneMode = TONES_OFF;
  memcpy(patternBits, bits, length + 1);
  patternLength = length;
  patternPin = TONE_PINS[slot - 1];
  patternHigh = false;
  digitalWrite(patternPin, LOW);
  patterning = slot;
  patternStartedAt = millis();
  patternTimer.begin(patternTick, 500000.0f / hz);
  return true;
}

static void handle(const char *command) {
  if (command[0] == '?' && command[1] == '\0') {
    reportStatus();
  } else if (command[0] == 'e' && (command[1] == ' ' || command[1] == '\0')) {
    Serial.println(command);
  } else if (command[0] == 'b' && command[1] == '\0') {
    blinkFastUntil = millis() + BLINK_FAST_MS;
    Serial.println("blink fast");
  } else if (command[0] == 't' && command[1] == ' ' && command[2] == '0' &&
             command[3] == '\0') {
    stopSpeaking();
    Serial.println("tone off");
  } else if (command[0] == 't' && command[1] == ' ' && command[2] >= '1' &&
             command[2] <= '0' + (char)TONE_SLOTS && command[3] == '\0') {
    stopSpeaking();
    toneMode = TONES_OFF;
    speaking = command[2] - '0';
    speakingAt = millis();
    tone(TONE_PINS[speaking - 1], SPEAKER_HZ[speaking - 1]);
    Serial.print("tone ");
    Serial.print(speaking);
    Serial.print(' ');
    Serial.println(SPEAKER_HZ[speaking - 1]);
  } else if (command[0] == 't' && command[1] == ' ' && command[2] >= '1' &&
             command[2] <= '0' + (char)TONE_SLOTS && command[3] == ' ' &&
             atoi(command + 4) >= SWEEP_MIN_HZ &&
             atoi(command + 4) <= SWEEP_MAX_HZ) {
    stopSpeaking();
    toneMode = TONES_OFF;
    speaking = command[2] - '0';
    speakingAt = millis();
    int hz = atoi(command + 4);
    tone(TONE_PINS[speaking - 1], hz);
    Serial.print("tone ");
    Serial.print(speaking);
    Serial.print(' ');
    Serial.println(hz);
  } else if (command[0] == 'n' && command[1] == ' ' && command[2] == '0' &&
             command[3] == '\0') {
    stopSpeaking();
    Serial.println("pattern off");
  } else if (command[0] == 'n' && command[1] == ' ' && command[2] >= '1' &&
             command[2] <= '0' + (char)TONE_SLOTS && command[3] == ' ' &&
             startPattern(command[2] - '0', command + 4)) {
    Serial.print("pattern ");
    Serial.print(patterning);
    Serial.print(' ');
    Serial.println(command + 4);
  } else if (command[0] == 'l' && command[1] == '\0') {
    stopSpeaking();
    toneMode = TONES_CHASE;
    toneStartedAt = millis();
    Serial.println("tone leds");
  } else if (command[0] == 'l' && command[1] == ' ' && command[2] == '0' &&
             command[3] == '\0') {
    stopSpeaking();
    toneMode = TONES_OFF;
    Serial.println("tone leds off");
  } else if (command[0] == 'l' && command[1] == ' ' && command[2] >= '1' &&
             command[2] <= '0' + (char)TONE_SLOTS && command[3] == '\0') {
    stopSpeaking();
    toneMode = TONES_HOLD;
    toneHeld = command[2] - '0';
    toneStartedAt = millis();
    Serial.print("tone led ");
    Serial.println(toneHeld);
  } else if (command[0] == 'p' && command[1] == ' ' && command[2] == '0' &&
             command[3] == '\0') {
    pixelsOff();
    Serial.println("pixels off");
  } else if (command[0] == 'p' && command[1] == ' ' && command[2] == 'f' &&
             command[3] == '\0') {
    pixelsOff();
    for (unsigned body = 1; body <= FEMALE_BODIES; body++) {
      showBody(body, true);
    }
    femalesLit = true;
    pixelsLitAt = millis();
    Serial.println("pixels females");
  } else if (command[0] == 'p' && command[1] == ' ' && command[2] == 'm' &&
             command[3] == '\0') {
    pixelsOff();
    showMales(true);
    malesLit = true;
    pixelsLitAt = millis();
    Serial.println("pixels males");
  } else if (command[0] == 'p' && command[1] == ' ' && command[2] == 'a' &&
             command[3] == ' ' && command[4] >= '1' &&
             command[4] <= '0' + (char)FEMALE_BODIES && command[5] == ' ' &&
             command[6] > '0' + (char)FEMALE_BODIES &&
             command[6] <= '0' + (char)PIXEL_BODIES && command[7] == '\0') {
    pixelsOff();
    pairFemale = command[4] - '0';
    pairMale = command[6] - '0';
    showPair(pairFemale, pairMale, true);
    pixelsLitAt = millis();
    Serial.print("pixels pair ");
    Serial.print(pairFemale);
    Serial.print(' ');
    Serial.println(pairMale);
  } else if (command[0] == 'p' && command[1] == ' ' && command[2] >= '1' &&
             command[2] <= '0' + (char)PIXEL_BODIES && command[3] == '\0') {
    pixelsOff();
    pixelsLit = command[2] - '0';
    pixelsLitAt = millis();
    showBody(pixelsLit, true);
    Serial.print("pixels ");
    Serial.println(pixelsLit);
  } else if (command[0] == 'p' && command[1] == ' ' && command[2] >= '1' &&
             command[2] <= '0' + (char)PIXEL_BODIES && command[3] == ' ' &&
             onlyPixel(command[2] - '0', atoi(command + 4))) {
    Serial.print("pixel ");
    Serial.print(pixelsLit);
    Serial.print(' ');
    Serial.println(atoi(command + 4));
  } else if (command[0] == 'd' && command[1] == ' ' && command[2] >= '1' &&
             command[2] <= '0' + (char)PIXEL_BODIES && command[3] == '\0') {
    pixelsOff();
    dataHeld = command[2] - '0';
    dataHeldAt = millis();
    digitalWrite(PIXEL_PINS[dataHeld - 1], HIGH);
    Serial.print("data ");
    Serial.print(dataHeld);
    Serial.println(" high");
  } else if (command[0] == 's' && command[1] == '\0') {
    reportSensors();
  } else if (command[0] == 'm' && command[1] == ' ' && command[2] >= '1' &&
             command[2] <= '0' + (char)MIC_BODIES && command[3] == '\0') {
    reportMicrophone(command[2] - '0', MIC_SAMPLES);
  } else if (command[0] == 'm' && command[1] == ' ' && command[2] >= '1' &&
             command[2] <= '0' + (char)MIC_BODIES && command[3] == ' ' &&
             atoi(command + 4) >= 2 && atoi(command + 4) <= MIC_SAMPLES) {
    reportMicrophone(command[2] - '0', atoi(command + 4));
  } else {
    Serial.println("error commands: ? | e <text> | b | l [0-5] | t [0-5] [hz] | n [0-5] [hz] [bits] | m [1-5] [count] | p [0-5|f|m] [k] | p a <f> <m> | d [1-5] | s");
  }
}

static void readCommands() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\r') {
      continue;
    }
    if (c == '\n') {
      line[lineLength] = '\0';
      handle(line);
      lineLength = 0;
      continue;
    }
    if (lineLength < LINE_LENGTH - 1) {
      line[lineLength++] = c;
    }
  }
}

static void driveLed() {
  unsigned long now = millis();
  unsigned long period = now < blinkFastUntil ? BLINK_FAST_PERIOD_MS : HEARTBEAT_MS;
  digitalWriteFast(LED_PIN, (now / period) % 2 ? HIGH : LOW);
}

// Which slots are lit now, as a bit per slot (bit 0 = TONE 1).
static unsigned toneLedsLit() {
  unsigned long elapsed = millis() - toneStartedAt;
  if (toneMode == TONES_CHASE) {
    unsigned long chase = (unsigned long)TONE_STEP_MS * TONE_SLOTS;
    if (elapsed < chase) {
      return 1u << (elapsed / TONE_STEP_MS);
    }
    if (elapsed < chase + TONE_ALL_MS) {
      return (1u << TONE_SLOTS) - 1;
    }
    toneMode = TONES_OFF;
  } else if (toneMode == TONES_HOLD) {
    if (elapsed < TONE_HOLD_MS) {
      return 1u << (toneHeld - 1);
    }
    toneMode = TONES_OFF;
  }
  return 0;
}

static void driveToneLeds() {
  unsigned lit = toneLedsLit();
  for (unsigned i = 0; i < TONE_SLOTS; i++) {
    if (speaking == i + 1 || patterning == i + 1) {
      continue;  // tone() or the pattern's timer has this pin
    }
    digitalWrite(TONE_PINS[i], (lit >> i) & 1 ? HIGH : LOW);
  }
}

void loop() {
  readCommands();
  driveLed();
  if (speaking != 0 && millis() - speakingAt >= SPEAKER_MS) {
    stopSpeaking();
  }
  if (patterning != 0 && millis() - patternStartedAt >= PATTERN_HOLD_MS) {
    stopPattern();
  }
  driveToneLeds();
  if (dataHeld != 0 && millis() - dataHeldAt >= DATA_HOLD_MS) {
    releaseData();
  }
  if ((pixelsLit != 0 || femalesLit || malesLit) && millis() - pixelsLitAt >= PIXEL_HOLD_MS) {
    pixelsOff();
  }
  if (pairFemale != 0 && millis() - pixelsLitAt >= PAIR_HOLD_MS) {
    pixelsOff();
  }
}
