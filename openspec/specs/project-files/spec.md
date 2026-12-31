# project-files Specification

## Purpose
How a UQAC project receives the user's files and folders: the Windows or macOS dialogs that pick them in front of Hermes, the copy of what the user gives into the phase's `userfileinput/` folder without overwriting anything, and the opening of a project document or folder on the user's computer.

## Requirements

### Requirement: Pick a folder or a file in a dialog
The `uqac_project` tool SHALL open the system dialog on the user's computer for action `pick_folder` (folder) or `pick_file` (file), with the optional `title` and `start` folder. On Windows it SHALL run `scripts/pick-path.ps1`; on macOS it SHALL use `choose folder` or `choose file`. On another system it SHALL answer that no dialog exists and ask for the typed path.

#### Scenario: Folder chosen on Windows
- **WHEN** the agent calls `uqac_project` with `{"action": "pick_folder"}` on Windows and the user picks `C:\Users\me\Documents\Dossiers`
- **THEN** the tool answers « ✓ Folder chosen: C:\Users\me\Documents\Dossiers » with the path without a trailing backslash

#### Scenario: Dialog cancelled
- **WHEN** the user closes the dialog without choosing
- **THEN** the tool answers that the user closed the dialog without choosing, and asks whether to open it again or to type the path

### Requirement: Dialog closes after five minutes
The dialog SHALL close by itself after 300 seconds, and the tool SHALL then answer that no item was chosen within 5 minutes and that the agent SHALL ask again.

#### Scenario: No answer for five minutes
- **WHEN** the dialog stays open for 300 seconds without a choice
- **THEN** the tool answers « ✗ No folder chosen: the dialog closed after 5 minutes. Ask the user again. » and the dialog is gone

### Requirement: Chosen items copied into the phase
When `pick_folder` or `pick_file` has a `project` (the project folder) and a `phase` (default 1), the chosen item SHALL be copied at once into `<phase folder>/userfileinput/` of that project, and the answer SHALL give the copy's path after the « ✓ … chosen » line.

#### Scenario: File chosen for phase 1
- **WHEN** the agent calls `pick_file` with the project `C:\Users\me\Documents\UQAC\Test` and the user chooses `C:\Users\me\Desktop\fiche.docx`
- **THEN** `C:\Users\me\Documents\UQAC\Test\1-fiche-initiative\userfileinput\fiche.docx` exists and the answer names that copy

### Requirement: Folders copied whole within limits
A folder given to `pick_folder` with a project, or to `save_file`, SHALL be copied with everything in it into `userfileinput/` only when it holds at most 2000 files and at most 1 GB; a larger folder SHALL be refused with a message asking for a smaller folder or the files themselves.

#### Scenario: Folder over the limit
- **WHEN** the user gives a folder of 2001 files
- **THEN** nothing is copied and the answer says the folder is too big (over 2000 files or 1 GB)

### Requirement: Never copy a folder containing the project
The tool SHALL refuse to copy a folder that is the project itself, contains the project, or lies inside it, and SHALL say to choose the folder of the documents themselves.

#### Scenario: Folder that contains the project
- **WHEN** the user gives the parent folder of the project as a folder to save
- **THEN** nothing is copied and the answer says the folder contains the project

### Requirement: Nothing overwritten
A copy SHALL never overwrite an existing file or folder: a taken name SHALL become « name (2) », « name (3) »…, and a file identical to one already in `userfileinput/` SHALL not be copied again.

#### Scenario: Same name already present
- **WHEN** `userfileinput/` already holds `fiche.docx` and a different `fiche.docx` is saved
- **THEN** the new file is saved as `fiche (2).docx` and the existing file is unchanged

#### Scenario: Identical file already present
- **WHEN** the same `fiche.docx` with the same bytes is saved again
- **THEN** no copy is made and the answer says « ✓ Already in the project »

### Requirement: Files attached in the chat saved
Action `save_file` with `path` (and `phase`, default 1) SHALL copy the file or folder the user attached into `userfileinput/` under the same rules; a relative path SHALL be read from the current working folder, and an empty path or a path that does not exist SHALL be refused with « ✗ No file or folder ».

#### Scenario: Attachment that does not exist
- **WHEN** `save_file` gets a path that is not on disk
- **THEN** the tool answers « ✗ No file or folder » and copies nothing

### Requirement: Word documents of phases 4 to 6
`save_document` SHALL keep a Word file made by the agent as the next version of a deliverable: `CHARTE`, `ARCHITECTURE` and `BACKLOG` (phase 4), `RAPPORT` and `REGISTRE-DECISIONS` (phase 5), `FERMETURE` (phase 6), named `<code>_<AAAAMMJJ>_<titre>_V<n>.docx` in the phase folder. Without a file it SHALL say the version to write. It SHALL refuse a file that is not a readable Word document, that does not state that version, or that lies in the project folder, and SHALL never replace a version. `read_document` SHALL read any deliverable as `read_fiche` does.

#### Scenario: Wrong version inside
- **WHEN** the next version is V2 and the file only says V1
- **THEN** nothing is saved and the answer says which version to write

### Requirement: Independent review before approval
Before the user is asked to approve a deliverable, in every phase, the agent SHALL have it read by a sub-agent that did not write it. `independent_review` SHALL return its brief: the document, the earlier deliverables and the phase's answers and files, what to look for, and to change nothing. With `findings`, it SHALL append them, each with its level and what was decided, to `<phase>/userreference/<AAAAMMJJ>_<code>_Relecture-independante.md`. The answer that saves a deliverable to approve SHALL remind the agent of it.

#### Scenario: Nothing found
- **WHEN** `independent_review` is called with an empty list of findings
- **THEN** the file says no problem was found in that version

### Requirement: Comparison copy of each new version
From the second version of a deliverable on, `write_fiche`, `write_dossier`, `write_affaires` and `save_document` SHALL also save `<phase>/comparaisons/<code>_<date>_<titre>_Comparaison-V<n-1>-V<n>.docx`, and give its link. It is the new version with what was added since the version before as tracked insertions and what was removed as tracked deletions, paragraph by paragraph and table row by table row: accepting them all SHALL give the text of the new version, refusing them all the text of the old one, where the user's own tracked changes count as accepted. Only text is compared, not formatting. Every page SHALL say that it is a comparison copy and name the official document. The versions SHALL not be changed, and the copy SHALL never be taken for a version. When the text is the same, no copy is made and the reply says so. When it cannot be made, the version is saved all the same and the user is warned.

`compare_versions` SHALL do the same on demand for any two versions of a deliverable (`document`, default: the phase's main one, its last two).

#### Scenario: Revision after comments
- **WHEN** `write_dossier` saves V2 while V1 is there
- **THEN** `comparaisons/DO_<date>_<titre>_Comparaison-V1-V2.docx` shows only what changed as tracked changes, by « Comparaison V1 → V2 »

#### Scenario: The user already wrote in the copy
- **WHEN** the comparison is asked again and the copy holds a comment or an edit
- **THEN** the copy is kept as it is

### Requirement: What the user writes in the comparison copy is read
`read_fiche`, `read_dossier` and `read_affaires` SHALL also report the comments left in the comparison copies of the version, and the texts the user changed or the changes they refused there, never the copy's own changes. The agent SHALL confirm those texts with the user before applying them. `resume` and the page SHALL count them with what remains to be treated.

#### Scenario: Comment in the copy only
- **WHEN** the user comments the copy and not the version, then asks for changes
- **THEN** the report of the version lists the comment, with the name of the copy

### Requirement: Open a project document on the computer
The agent SHALL open a document only when the user chose or asked it.

Action `open_file` with `path` SHALL open that file with its default application (Word for a `.docx`) only when it is an existing file inside the project folder; a path outside the project SHALL be refused with « ✗ « path » must be an existing file inside the project ».

#### Scenario: Document outside the project
- **WHEN** `open_file` gets the path of a file outside the project folder
- **THEN** nothing is opened and the answer refuses the path

### Requirement: Open a project item from the page
`POST /workspace/{id}/open` SHALL open on this computer the project folder (`folder`), its latest fiche (`fiche`), its latest dossier d'opportunité (`dossier`), its latest dossier d'affaires (`affaires`), or a step's spoken summary (`audio`, with `phase`, `number` and `card`). Any other value SHALL answer 404 « Choix inconnu. ».

#### Scenario: Opening the latest fiche
- **WHEN** the page posts `{"what": "fiche"}` for a UQAC project that has a fiche d'initiative
- **THEN** the latest fiche opens in Word and the response is `{"ok": true}` with the opened path

#### Scenario: Missing dossier
- **WHEN** the page posts `{"what": "dossier"}` for a project with no dossier d'opportunité
- **THEN** the response is 404 with « Aucun dossier d'opportunité dans ce projet. »

#### Scenario: Project that is not UQAC
- **WHEN** the page posts to `/workspace/{id}/open` for a Hermes project whose `AGENTS.md` lacks « Type : UQAC »
- **THEN** the response is 400 with the code `not_uqac`
