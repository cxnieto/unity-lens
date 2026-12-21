# UL007 empty-unity-message: empty Update, Start and similar

Unity finds message methods such as `Update` by name when the script loads and calls them even if they are empty. An empty `Update` on many objects still costs a native-to-managed call per object per frame. The empty `Start` and `Update` stubs from the script template are the usual source.

## Fix

Delete the empty method.
