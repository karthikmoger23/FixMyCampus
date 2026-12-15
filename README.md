# FixMyCampus

A beginner-friendly campus issue reporting and tracking website built with HTML, CSS, JavaScript, Python Flask and SQLite.

## 1. Requirements
- Python 3.10 or newer
- Visual Studio Code
- A web browser

## 2. Open the project
1. Extract `FixMyCampus.zip`.
2. Open VS Code.
3. Select **File > Open Folder**.
4. Choose the `FixMyCampus` folder.

## 3. Open the VS Code terminal
Select **Terminal > New Terminal**.

## 4. Create a virtual environment (recommended)
Windows PowerShell:
```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
```
If PowerShell blocks activation, run:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

## 5. Install Flask
```powershell
py -m pip install -r requirements.txt
```

## 6. Run the website
```powershell
py app.py
```
Open this address in your browser:
http://127.0.0.1:5000

## Demo administrator login
- Email: `admin@fixmycampus.local`
- Password: `Admin@123`

Change the demo password and `SECRET_KEY` before any real deployment. This demo is intended for local college-project development.

## Student account
Use **Register** to create a student account. Public registration always creates a student account; it cannot create an administrator.

## Main features
- Student registration and login
- Password hashing
- Student complaint submission with optional photo
- Complaint categories and campus locations
- Search and category filtering
- Student dashboard and complaint history
- Admin dashboard and complaint management
- Staff assignment and status updates
- SQLite database created automatically

## Notes
- The database file `fixmycampus.db` is created automatically on first run.
- Uploaded photos are stored in `static/uploads`.
- Allowed photo formats: PNG, JPG, JPEG, GIF and WEBP.
- Maximum photo size: 5 MB.
- Do not publish the demo credentials or use the development secret key on a public server.
