# LMS Deployment

Upload the generated ZIP directly to an LMS that supports SCORM 1.2.

The ZIP root contains:

```text
imsmanifest.xml
index.html
css/style.css
js/app.js
js/scorm.js
pages/
```

Runtime tracking uses:

- `cmi.core.lesson_status`
- `cmi.core.lesson_location`
- `cmi.core.score.raw`
- `cmi.core.score.min`
- `cmi.core.score.max`
- `cmi.suspend_data`

Completion is based on highest page viewed divided by total pages. The default threshold is 90%.

Before production use, test at least one generated package in SCORM Cloud or the target LMS.
