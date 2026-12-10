# Uploading CampusLoop to GitHub (website only, no Git commands)

## 1. Prepare the folder
1. Run the application once and take the screenshots (see `SCREENSHOTS.md`).
2. Delete the `data/campusloop.db` file, any `__pycache__` folders and any `venv` or `.venv` folder from the project folder.
   The website upload does **not** read `.gitignore`, so anything left in the folder will be uploaded.
3. Make sure hidden files are visible so `.gitignore` is included
   (Windows: View > Show > Hidden items. macOS: press Cmd + Shift + . in Finder).

## 2. Create the repository
1. Sign in at https://github.com and click **New** (or **+ > New repository**).
2. Repository name: `CampusLoop`.
3. Description: "University lost and found web application built with FastAPI, SQLite and vanilla JavaScript."
4. Choose **Public**. Leave "Add a README file" **unticked** (you already have one).
5. Click **Create repository**.

## 3. Upload the files
1. On the empty repository page click **uploading an existing file**.
2. Open your CampusLoop folder on your computer, select everything inside it
   (`app`, `templates`, `static`, `data`, `screenshots`, `docs`, `tests`, `README.md`, `requirements.txt`,
   `requirements-dev.txt`, `.gitignore`) and drag it into the browser window.
   Folders and their contents are uploaded together.
3. Wait until every file shows as uploaded.
4. In "Commit changes" type a message such as `Add CampusLoop project`, keep
   **Commit directly to the main branch** selected, and click **Commit changes**.
5. If GitHub refuses a large upload, upload the folders in two or three batches.

## 4. Check the result
- The README displays on the repository page and the screenshots appear in it.
- `data/` contains only `.gitkeep`, and there is no `.db` file.
- Open the repository on a phone or in a private window to confirm it is public.

## 5. Finish the repository page
- Click the gear icon beside **About** and add topics such as `fastapi`, `sqlite`, `python`, `javascript`, `lost-and-found`.
- Optionally pin the repository to your profile.
