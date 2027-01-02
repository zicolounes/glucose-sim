// Goes in my Google Sheet's Apps Script project, in its OWN file (GlucoseApp.gs).
// Code.gs there is my NeetCode sync: leave it and its lastSha property alone.
// It hands the Food Log tab to my app, but only to someone who sends the right SHEET_KEY.
// SHEET_KEY lives in Project Settings > Script Properties, never in this file.
function doPost(e) {
  const key = PropertiesService.getScriptProperties().getProperty("SHEET_KEY");
  let sent = "";
  try { sent = JSON.parse(e.postData.contents).key; } catch (error) {}
  if (!key || sent !== key) return glucoseAnswer({ error: "wrong key" });
  const tab = SpreadsheetApp.getActive().getSheetByName("Food Log");
  return glucoseAnswer({ rows: tab.getRange(1, 1, tab.getLastRow(), 7).getDisplayValues() });
}

function glucoseAnswer(data) {
  return ContentService.createTextOutput(JSON.stringify(data)).setMimeType(ContentService.MimeType.JSON);
}
