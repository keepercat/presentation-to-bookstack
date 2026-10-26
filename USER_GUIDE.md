# Embedding presentations in BookStack

With **pptx-to-bookstack** you can show PowerPoint presentations directly on a BookStack page. Readers page through the slides in the browser, no download is needed.

**Address:** https://folien.example.com

## 1. Logging in

1. Open https://folien.example.com.
2. Log in with your **username** (e.g. `jdoe`) and your **password**. Depending on the installation this is your Windows account or a local account created by the administrator.
3. You are logged out automatically after 8 hours. To log out earlier, click **Log out** at the top right.

> The overview only shows the presentations you uploaded yourself.

## 2. Uploading a presentation

1. Drag the file onto the field **"Drop a PowerPoint file here or click"**, or click the field and choose the file.
2. The upload starts immediately. The list first shows **"converting…"**.
3. Wait until the status changes to **"ready"**. The page refreshes by itself. Large presentations can take a few minutes.

**Allowed file types:** PPTX, PPSX, ODP and PDF, up to 200 MB.

| Format | Extension |
|---|---|
| PowerPoint presentation | `.pptx` |
| PowerPoint slide show | `.ppsx` |
| OpenDocument presentation | `.odp` |
| PDF | `.pdf` |

Other file types (Word, Excel, images, …) are rejected, and so is a file that has only been renamed. The old PowerPoint format **.ppt** is not accepted either: open such files in PowerPoint and save them as **.pptx** via **File → Save As**.

> **Note:** Animations, slide transitions, videos and audio are not preserved. Each slide is shown as an image of its final state.

## 3. Embedding the presentation in BookStack

1. In the overview, click **"Copy iframe code"** next to your presentation.
2. Open the desired page in BookStack and click **Edit**.
3. Paste the code:
   - **WYSIWYG editor:** click **Source code** (`</>`) in the toolbar, paste the code where you want it and confirm.
     Alternatively: **Insert/edit media** → tab **Embed** → paste the code.
   - **Markdown editor:** paste the code on a line of its own.
4. **Save** the page. The presentation is now shown directly on the page.

## 4. Using the presentation

| Action | How |
|---|---|
| Next slide | Arrow **›** on the right, click the right half of the image, right arrow key or space bar |
| Previous slide | Arrow **‹** on the left, click the left half of the image or left arrow key |
| First / last slide | Home / End key |
| Fullscreen | Button **⛶** at the bottom right, leave with Esc |
| Smartphone / tablet | Swipe left or right |

The current slide number is shown at the bottom right (e.g. `3 / 12`).

> For the keyboard to work, click into the presentation once first.

## 5. Updating a presentation

If a presentation changes, use **Replace** – not delete and upload again. This keeps the iframe code the same, so the BookStack page does not need to be changed.

1. Click **"Replace…"** next to the presentation and choose the new file.
2. Until the new version has been converted, the previous version is still shown.
3. If the conversion fails, the previous version is kept.

## 6. Deleting a presentation

1. Click **Delete** and confirm the prompt.
2. **Caution:** the presentation disappears immediately from all BookStack pages where it is embedded. Remove the iframe code there afterwards.

## Common problems

| Problem | Solution |
|---|---|
| Login fails. | Enter the username without the domain (`jdoe`, not `EXAMPLE\jdoe`). Check whether your password has expired or your account is locked. |
| The status says "Error". | Open the file in PowerPoint, save it as **.pptx** and upload it again. Alternatively export it as **PDF** and upload the PDF. |
| Fonts look different. | Rare fonts may not exist on the server. Export the presentation as PDF with the option "Embed fonts" and upload the PDF. |
| BookStack shows "Content blocked". | Contact IT. |
| The old version is still shown after replacing. | Reload the page (Ctrl + F5). |
| A colleague's presentation is not visible. | Every user only sees their own presentations. Only the creator and administrators can edit them. |

**If you have questions,** contact IT.
