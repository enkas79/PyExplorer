🚀PyExplorer is a lightweight and intuitive remote file explorer specifically designed for Raspberry Pi. Built with Python and PyQt6, it allows you to manage your remote files as if they were on your local machine.

🌟 Features
Device Management: Save multiple Raspberry Pi connections with aliases, IP addresses, and credentials.

Secure Connection: Uses SSH/SFTP protocol for safe data transfer.

Sidebar Navigation: Quickly switch between your saved devices.

File Operations:

Double-click to Open: Open remote files directly with your PC's default applications.

Upload/Download: Easy file transfer between your PC and Raspberry Pi.

Delete: Manage remote storage directly from the UI.

Context Menu: Right-click support for all major file operations.

PyExplorer saves each server's SSH host key in its own `known_hosts` file after the first successful SFTP connection and checks that key on later connections. It uses the OS keyring for saved passwords when available. If saving to the keyring fails, passwords may be stored in the local profile file in plain text.

🛠️ Requirements
To run PyExplorer, you need Python installed on your system along with the following libraries:

Bash
pip install -r requirements.txt
🚀 How to Use
Clone the repository (or download the code).

Run the application:

Bash
python src/main.py
Add a device: Enter a Name, IP, Username, and Password, then click Save.

Connect: Select a device from the sidebar and hit Connect.

**Reset SSH host keys**

If PyExplorer reports that a server's host key has changed, verify that you are connecting to the intended server before resetting its saved key.

- **Reset SSH → Reimposta chiavi di un host…** removes the saved keys for one IP address or hostname. Enter the address and confirm. The next successful SFTP connection saves the new key.
- **Reset SSH → Reimposta tutte le chiavi SSH…** clears PyExplorer's entire host key store after confirmation.

👤 Author
Enrico Martini - Lead Developer

GitHub: enkas79

📝 Version
Current Version: 1.11.0

📄 License
This project is licensed under the MIT License.
