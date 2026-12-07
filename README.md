# VANTERION COMMIT BOT

Discord bot for committing and pushing real local file changes to GitHub.

## Commands
- /commit - commit and push pending changes.
- /auto enabled:true - enable periodic checks.
- /auto enabled:false - disable periodic checks.
- /interval minutes:15 - set the check interval (5 to 1440 minutes).
- /status - show bot and repository status.
- /history - show the latest five commits.

Auto mode only commits actual changes already present in the watched local clone. It never creates empty commits or fake file changes.

## VPS setup
1. Install Python 3.10+ and Git.
2. Run this bot from its own folder, separate from the watched repository.
3. Clone https://github.com/Vanterion/asasqa55.git into /opt/repos/asasqa55.
4. Configure Git authentication for that clone using an SSH key or Git credential helper. Do not put credentials in source code.
5. Copy .env.example to .env and fill in your Discord bot token and numeric Discord user ID.
6. Install and run:

   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python main.py

7. Invite the Discord application with the bot and applications.commands scopes.

The watched clone must have an origin remote and an upstream branch configured so git push works. Keep .env private and never share your bot token.
