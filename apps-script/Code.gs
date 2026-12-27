/**
 * Santa Marina Tracker mail endpoint.
 * Uses MailApp only: it can send mail but cannot read the Gmail inbox.
 */
function doPost(e) {
  try {
    const props = PropertiesService.getScriptProperties();
    const expected = props.getProperty("WEBHOOK_SECRET");
    if (!expected) return json_({ok:false, error:"WEBHOOK_SECRET is not configured"}, 500);

    const data = JSON.parse((e && e.postData && e.postData.contents) || "{}");
    if (!data.secret || data.secret !== expected) {
      return json_({ok:false, error:"Unauthorized"}, 401);
    }

    const to = String(data.to || "");
    const subject = String(data.subject || "Santa Marina tracker alert");
    const body = String(data.body || "");
    if (to !== "Lucdingen010@gmail.com" || !body) {
      return json_({ok:false, error:"Invalid recipient or empty message"}, 400);
    }
    if (MailApp.getRemainingDailyQuota() < 1) {
      return json_({ok:false, error:"Daily email quota reached"}, 429);
    }

    MailApp.sendEmail(to, subject, body, {name:"Santa Marina Tracker"});
    return json_({ok:true, sent:1});
  } catch (err) {
    return json_({ok:false, error:String(err && err.message || err)}, 500);
  }
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}
