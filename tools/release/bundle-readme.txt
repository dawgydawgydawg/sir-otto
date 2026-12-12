sir-otto: Mixxx with the Serato feel (@TITLE@)
https://github.com/dawgydawgydawg/sir-otto

ON LINUX
  1. Double-click install.sh and choose "Run in Terminal".
     If it opens as text, or nothing happens: right-click in this folder, "Open in Terminal",
     then type   bash install.sh   and press Enter.
  2. Answer its questions (Enter takes the answer in capitals).
  3. Start Mixxx. Plug your controller in first.

  The installer works inside your home folder only and needs no password. It copies everything it replaces to a
  backup folder first. If Mixxx is not installed yet it offers to install it; that one step asks your password.
  To undo it all:   bash install.sh --uninstall

ON macOS OR WINDOWS (by hand, not tested there)
  Install Mixxx 2.5 from https://mixxx.org/download/ and start it once. Then open Mixxx's settings folder
  (macOS: ~/Library/Containers/org.mixxx.mixxx/Data/Library/Application Support/Mixxx,
   Windows: %LOCALAPPDATA%\Mixxx) and copy:
    - the folder  skins/serato-style/build/Serato   into its  skins  folder;
    - the files in  controllers/<your controller>/mapping  and  controllers/common  into its  controllers  folder.
  In Mixxx: Preferences > Interface > Skin > Serato, and Preferences > Controllers > your controller >
  Load Mapping > the one that ends in "(Serato style)" > Enabled.
