# Download & Decrypt WhatsApp Backup from Google Drive

Guide to download and decrypt WhatsApp backup from Google Drive on Windows.

<br/>

## Prerequisites

1. [pyenv-win](https://github.com/pyenv-win/pyenv-win?tab=readme-ov-file#quick-start)
2. [git-for-windows](https://gitforwindows.org/)
3. [wabdd](https://pypi.org/project/wabdd)
4. [wa-crypt-tools](https://pypi.org/project/wa-crypt-tools)
5. Google account with WhatsApp backup on Google Drive
   - https://myaccount.google.com/dashboard/android
   - https://one.google.com/backup/management/WhatsApp

<br/>

## Download WhatsApp Backup from Google Drive

1. Install Python with `pyenv-win`.
2. Install `git-for-windows`.
3. Install `wabdd` package using the following command:

   ```bash
   pip install wabdd
   ```
4. Follow this guide to get your Google `oauth_token`: [getting-the-oauth_token](https://github.com/giacomoferretti/WhatsApp-backup-downloader-decryptor?tab=readme-ov-file#getting-the-oauth_token).

   ❗ Make sure to copy the `oauth_token`, save it somewhere safe, and never share it with anyone.
5. Create new folder on your desktop and name it **wa-bak**.
6. Open **Command Prompt** (cmd) in the **wa-bak** folder.
7. Run the following command to get Google token:

   ```bash
   wabdd token <YOUR_GOOGLE@EMAIL.ADDRESS>
   ```
   Replace `<YOUR_GOOGLE@EMAIL.ADDRESS>` with your Google email address that has WhatsApp backup on Google Drive.  
   Paste the `oauth_token` when prompted and click <kbd>Enter</kbd>.
8. Wait for the command to finish, you will see a new folder named `tokens` in the **wa-bak** folder.
9. Run the following command to download your WhatsApp backup from Google Drive:

   ```bash
   wabdd download --token-file "./tokens/<YOUR_GOOGLE_EMAIL_ADDRESS>_token.txt"
   ```
   Replace `<YOUR_GOOGLE_EMAIL_ADDRESS>` with your actual Google email address.
10. Wait for the command to finish, you will see a new folder named `backups/<PHONE_NUMBER_BACKUP_DATE>` in the **wa-bak** folder.

<br/>

## Get Encryption Key

Before decrypting your WhatsApp backup, you need the encryption key from your Android device.

### Rooted Android Device

1. Install [Amaze File Manager](https://github.com/TeamAmaze/AmazeFileManager?tab=readme-ov-file#readme).
2. Open **Amaze File Manager** → grant root access → navigate to `/data/data/com.WhatsApp/files/`.
3. Copy the **key** file to the **wa-bak** folder.
   - `key`: for msgstore.db.crypt12, msgstore.db.crypt13, msgstore.db.crypt14
   - `encrypted_backup.key`: for msgstore.db.crypt15

### Non-Rooted Android Device

There are two ways to get the encryption key:

1. Your WhatsApp backup uses **end-to-end encryption** (E2EE), and you have the encryption key string (64-characters).
   
   Example:  
   <img src="./end-to-end_encryption_backup.png" alt="Example 64 Character Encryption Key" width="320px">

2. Using [WhatsApp Key/DB Extractor](https://github.com/KnugiHK/WhatsApp-Key-DB-Extractor?tab=readme-ov-file#readme) to extract the encryption key from your Android device (Android 4.0–13 only).

   Follow the [instructions](https://github.com/KnugiHK/WhatsApp-Key-DB-Extractor?tab=readme-ov-file#instructions) in the **WhatsApp Key/DB Extractor** repository to extract the encryption key and save it in the **wa-bak** folder.

   ❗ IMPORTANT:  
   - Use **WhatsApp Key/DB Extractor** at your own risk. The author is not responsible for any data loss or damage that may occur during the extraction process.
   - For Android 6.0 (SDK 23) and later, **WhatsApp Key/DB Extractor** will uninstall WhatsApp while keeping its data (`pm uninstall -k`) from your device and reinstall an older version of WhatsApp ([2.11.431](https://web.archive.org/web/20141112193155/http://www.WhatsApp.com/android/)).

<br/>

> [!NOTE]  
> 64-bit encryption key (`encrypted_backup.key`) only works for `msgstore.db.crypt15` file.

> [!TIP]  
> Convert **64-character encryption key** to `encrypted_backup.key` using [e2ee_to_key.py](./e2ee_to_key.py).  
> Run the following command:  
> ```bash
> python e2ee_to_key.py <64_CHARACTER_ENCRYPTION_KEY>
> ```

<br/>

## Decrypting WhatsApp Backup

After [downloading your WhatsApp backup](#download-whatsapp-backup-from-google-drive) and [getting the encryption key](#get-encryption-key), you can decrypt your WhatsApp backup using [WhatsApp Crypt Tools](https://github.com/ElDavoo/wa-crypt-tools?tab=readme-ov-file#readme).

1. Install `wa-crypt-tools` package using the following command:

   ```bash
   pip install wa-crypt-tools
   ```
2. Run the following command to decrypt your WhatsApp backup:

   ```bash
   # usage: wadecrypt [key_file] [encrypted_file] [output_name]

   # msgstore.db.crypt14
   wadecrypt key msgstore.db.crypt14 msgstore.db

   # msgstore.db.crypt15
   wadecrypt encrypted_backup.key msgstore.db.crypt15 msgstore.db
   ```

<br/>

## Credits

- [WhatsApp Backup Google Drive Downloader Decryptor](https://github.com/giacomoferretti/WhatsApp-backup-downloader-decryptor?tab=readme-ov-file#readme)
- [WhatsApp Key/DB Extractor](https://github.com/KnugiHK/WhatsApp-Key-DB-Extractor?tab=readme-ov-file#readme)
- [WhatsApp Crypt Tools](https://github.com/ElDavoo/wa-crypt-tools?tab=readme-ov-file#readme)
