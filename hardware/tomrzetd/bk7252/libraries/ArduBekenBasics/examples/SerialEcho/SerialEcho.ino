void setup() {
  Serial.begin(115200);
  Serial.println("ArduBeken Vision v0.1 - Serial ready");
}
void loop() {
  if (Serial.available()) {
    int c=Serial.read();
    if(c>=0) Serial.write((uint8_t)c);
  }
  static unsigned long last=0;
  if ((uint32_t)(millis()-last)>=1000) {
    last=millis();
    Serial.print("millis="); Serial.println(last);
  }
}
