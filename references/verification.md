# Verification

Screenshots are the evidence. Render, look, then claim it works.

## 1. Static checks

```bash
node --check app.js
node --check data.js
```

Schema check without a browser:

```bash
node -e "global.window={};require('./data.js');const D=window.QUIZ_DATA;
console.log(D.questions.length, D.meta.banks.map(b=>b.id+':'+b.count).join(','));
const bad=D.questions.filter(q=>!q.id||!q.stem||!q.answer||(q.type!=='judge'&&q.options.length<2));
console.log('bad',bad.length,'ids',new Set(D.questions.map(q=>q.id)).size);"
```

Also grep the built data for parsing leftovers:

```bash
grep -c "我的答案" data.js     # must be 0 in stems
```

## 2. Serve

```bash
python -m http.server 8123 --directory 刷题软件
```

Run it as a managed background job; kill it when done.

## 3. Render

Edge/Chrome headless, output path in the workspace:

```bat
msedge --headless=new --disable-gpu --hide-scrollbars ^
  --window-size=1440,1500 --virtual-time-budget=5000 ^
  --screenshot=shot-home.png --user-data-dir=%TEMP%\edgequiz ^
  http://127.0.0.1:8123/index.html
```

If the sandbox blocks the browser, the screenshot is simply not written — that
is a sandbox denial, not a page bug. Escalate once for the exact command if the
session allows it, otherwise fail loudly rather than guessing the layout.

## 4. Enter the practice view without clicking

Add a temporary switch, screenshot, then remove it:

```js
const demo = location.search.match(/demo=(bigdata|social|all)/);
if (demo) startSession({ bank: demo[1] });
```

**Remove it before packaging** and re-run `node --check`.

## 5. Narrow viewport

Headless Edge clamps the window to roughly **496px**, so `--window-size=390`
producs a 496px layout cropped to 390 — it looks broken when it is not. Test in
a 390px iframe instead:

```html
<iframe src="index.html?demo=bigdata" style="width:390px;height:1250px;border:0"></iframe>
```

Screenshot the wrapper at `--window-size=420,1270`.

## 6. Interaction

Same-origin iframe can click for you:

```html
<iframe id="f" src="index.html?demo=bigdata" style="width:390px;height:1250px;border:0"></iframe>
<script>
setTimeout(function(){
  var d = document.getElementById('f').contentDocument;
  d.querySelector('.option').click();
}, 1200);
</script>
```

The screenshot must show: selected option, 回答正确/错误 feedback, correct answer
text, progress incremented.

## 7. DOM assertions

`--dump-dom` gives the post-JS DOM, useful for filters:

```bat
msedge --headless=new --disable-gpu --virtual-time-budget=4000 --dump-dom ^
  --user-data-dir=%TEMP%\edgequiz http://127.0.0.1:8123/index.html?demo=social > dom.html
```

Check `<optgroup label="...">` count and labels, and that the bank segmented
control matches `meta.banks`.

## 8. Cleanup and package

Delete `_debug.html`, `_frame*.html`, `dom*.html`, screenshots stay out of the
app folder. Then zip:

```powershell
Compress-Archive -Path 刷题软件 -DestinationPath 刷题软件-<subjects>.zip
```

List the archive entries to confirm the launchers and readme are inside.
