// Goes in my Google Sheet's Apps Script project, in its OWN file (GlucoseApp.gs).
// Code.gs there is my NeetCode sync: leave it and its lastSha property alone.
// Two keys live in Project Settings > Script Properties, never in this file:
//   SHEET_KEY    my glucose app: may read the Food Log and Workouts tabs
//   WORKOUT_KEY  my gym tracker: may only add workouts, can't read anything
function doPost(e) {
  const keys = PropertiesService.getScriptProperties();
  let body = {};
  try { body = JSON.parse(e.postData.contents); } catch (error) {}
  if (!body || !body.key) return glucoseAnswer({ error: "wrong key" });
  if (body.key === keys.getProperty("WORKOUT_KEY")) return glucoseAnswer(addWorkouts(body.workouts));
  if (body.key !== keys.getProperty("SHEET_KEY")) return glucoseAnswer({ error: "wrong key" });

  const book = SpreadsheetApp.getActive();
  if (body.want === "workouts") {
    const tab = book.getSheetByName("Workouts");
    return glucoseAnswer({ workouts: tab ? tab.getRange(1, 1, tab.getLastRow(), 5).getDisplayValues() : [] });
  }
  const tab = book.getSheetByName("Food Log");
  return glucoseAnswer({ rows: tab.getRange(1, 1, tab.getLastRow(), 7).getDisplayValues() });
}

// workouts: [{id, n, t, end}] with t and end in milliseconds. Sending the same one twice adds it only once
function addWorkouts(workouts) {
  if (!Array.isArray(workouts)) return { error: "no workouts" };
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const book = SpreadsheetApp.getActive();
    let tab = book.getSheetByName("Workouts");
    if (!tab) {
      tab = book.insertSheet("Workouts", book.getNumSheets());
      tab.getRange("A:E").setNumberFormat("@");      // plain text, so Sheets doesn't change the dates
      tab.appendRow(["Date", "Start", "End", "Type", "ID"]);
    }
    const known = new Set(tab.getRange(1, 5, tab.getLastRow(), 1).getDisplayValues().map((row) => row[0]));
    const show = (time, format) => Utilities.formatDate(new Date(time), "America/New_York", format);
    const rows = [];
    for (const w of workouts) {
      if (!w || !w.id || !(w.t > 0) || !(w.end > w.t) || known.has(String(w.id))) continue;
      known.add(String(w.id));
      // the ' keeps a name that starts with = from running as a formula
      rows.push([show(w.t, "yyyy-MM-dd"), show(w.t, "h:mm a"), show(w.end, "h:mm a"), "'" + String(w.n || "lifted").slice(0, 60), String(w.id)]);
    }
    if (rows.length) tab.getRange(tab.getLastRow() + 1, 1, rows.length, 5).setNumberFormat("@").setValues(rows);
    return { added: rows.length };
  } finally {
    lock.releaseLock();
  }
}

function glucoseAnswer(data) {
  return ContentService.createTextOutput(JSON.stringify(data)).setMimeType(ContentService.MimeType.JSON);
}
