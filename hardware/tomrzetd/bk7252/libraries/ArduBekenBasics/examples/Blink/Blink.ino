void setup() {
  Serial.begin(115200);
  if (!digitalPinIsAllowed(LED_BUILTIN)) {
    Serial.println("LED disabled: verify P4 and select LED permission");
    return;
  }
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, HIGH);
}
void loop() {
  if (!digitalPinIsAllowed(LED_BUILTIN)) { delay(1000); return; }
  digitalWrite(LED_BUILTIN, LOW);
  delay(500);
  digitalWrite(LED_BUILTIN, HIGH);
  delay(500);
}
