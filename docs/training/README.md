# AutoPlay user training

Training material for new AutoPlay users. All screenshots were taken from the running app (NiceGUI web UI) against a small demo site. None are mock-ups.

| File | What it is |
|---|---|
| [AutoPlay_User_Training.pptx](AutoPlay_User_Training.pptx) | Training deck, 86 slides, modules 1–13 (16:9) |
| [AutoPlay_User_Training.pdf](AutoPlay_User_Training.pdf) | The same deck as PDF |
| [AutoPlay_Application_User_Guide.md](AutoPlay_Application_User_Guide.md) ([PDF](AutoPlay_Application_User_Guide.pdf)) | Step-by-step guide: install, start, find your way around, build a test, run it, read results, fix failures |
| [AutoPlay_Console_Feature_Reference.md](AutoPlay_Console_Feature_Reference.md) ([PDF](AutoPlay_Console_Feature_Reference.pdf)) | Every run and console control, button by button |
| [AutoPlay_End_to_End_Workflow_Diagram.png](AutoPlay_End_to_End_Workflow_Diagram.png) | One-page workflow, from setup to report |
| [AutoPlay_Source_and_Evidence_Appendix.md](AutoPlay_Source_and_Evidence_Appendix.md) ([PDF](AutoPlay_Source_and_Evidence_Appendix.pdf)) | How the material was made: runs, sources read, screenshot inventory, what was verified and what was not |
| [images/](images/) | The 49 annotated screenshots used everywhere above |
| [lite/AutoPlay_Lite_User_Training.pptx](lite/AutoPlay_Lite_User_Training.pptx) ([PDF](lite/AutoPlay_Lite_User_Training.pdf)) | Separate deck for AutoPlay Lite (AutomationLite folder): everything from creating pages and test cases to running and debugging, 86 slides, 59 real screenshots in `lite/images/` |
| [lite/AutoPlay_Lite_Demo.pptx](lite/AutoPlay_Lite_Demo.pptx) ([PDF](lite/AutoPlay_Lite_Demo.pdf)) | 15-slide demo deck for AutoPlay Lite with a say/do script in the speaker notes |
| [lite/AutoPlay_Lite_User_Guide.docx](lite/AutoPlay_Lite_User_Guide.docx) | Word user guide for AutoPlay Lite: the full training as a 56-page document with contents, figures and numbered legends |

Note: there is no tab called "Console". Tests run on the **Control** tab, and the console is its **Console output** panel.

## Updating the material

Edit the source, rebuild, and commit the source and the outputs together.

| To change | Edit | Then |
|---|---|---|
| Slide text, order or layout | `source/build.js` | Rebuild the deck and its PDF |
| A screenshot | Replace `images/<name>.png`, and its legend in `source/manifest.json` if markers changed | Rebuild the deck; the guides pick the image up |
| Guide, reference or appendix text | The `.md` file | Rebuild its PDF |
| Screenshot inventory in the appendix | `source/appendix.py` | Paste its output into the appendix |

### Rebuild the deck

Node.js 18 or later.

```bash
cd docs/training/source
npm install
node build.js
```

`build.js` writes `../AutoPlay_User_Training.pptx` (or the path given as its first argument) and applies the theme colours with `apply_theme.js`.

### Lite deck

Same helpers as `build.js`, own content and screenshots (`lite/images/`, `source/manifest_lite.json`):

```bash
cd docs/training/source
npm install
node build_lite.js          # writes ../lite/AutoPlay_Lite_User_Training.pptx and lite_doc.json
node build_lite_demo.js     # writes ../lite/AutoPlay_Lite_Demo.pptx (15 slides)
node build_lite_doc.js      # writes ../lite/AutoPlay_Lite_User_Guide.docx from lite_doc.json
cd ../lite
soffice --headless --convert-to pdf AutoPlay_Lite_User_Training.pptx
```

The Lite screenshots were taken from the committed `AutomationLite/` folder started with `AUTOPLAY_WORKSPACE` pointing at a copy of `source/demo/workspace` and `AUTOPLAY_PORT` set to a free port, with `shoot.py` as in the next section.

The Word guide has a static contents page with page numbers. After changing content, run `node build_lite_doc.js`, convert the .docx to PDF, run `python toc_pages.py <that pdf>` to refresh `toc_pages.json`, then run `node build_lite_doc.js` again.

### Deck PDF and workflow diagram

LibreOffice:

```bash
cd docs/training
soffice --headless --convert-to pdf AutoPlay_User_Training.pptx
```

The workflow diagram is the workflow slide of that PDF as an image. Check the slide number in the PDF first (it was 79):

```bash
pdftoppm -png -r 220 -singlefile -f 79 -l 79 AutoPlay_User_Training.pdf AutoPlay_End_to_End_Workflow_Diagram
```

### Guide PDFs

Uses the project's Playwright plus the `markdown` package:

```bash
pip install markdown
python docs/training/source/md2pdf.py docs/training
```

### New screenshots

`source/demo/` holds what the screenshots were taken against:

- `site/`: the demo portal (`index.html`, `register.html`), served with `python -m http.server 8765`
- `workspace/`: the DEMO system workspace (pages, the TC-DEMO-001 test, journeys). Copy the folder somewhere outside the repo, copy `env.example` to `.env` next to it, set `AUTOPLAY_WORKSPACE` to the copy and `AUTOPLAY_DOTENV_PATH` to that `.env`, then start the app with `python -m webapp`

`source/shoot.py` takes screenshots from a Playwright page with numbered red markers drawn from element boxes (`shot(page, name, [(locator, "label"), ...])`), and records each legend in `legend.json`. Output goes to `source/shots/` (ignored by git) or `SHOTS_DIR`. `annotate()` does the same on an existing image. Copy finished images into `images/` and their legends into `manifest.json` (`w`, `h`, `legend`).
