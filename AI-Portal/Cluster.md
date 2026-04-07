
## Tabby shortcuts 

| **Action**                             | **Shortcut**                     |
| -------------------------------------- | -------------------------------- |
| **New Tab**                            | `⌘ + T`                          |
| **Close Tab/Pane**                     | `⌘ + W`                          |
| **Split Pane Vertically**              | `⌘ + D`                          |
| **Split Pane Horizontally**            | `Shift + ⌘ + D`                  |
| **Switch Focus Between Panes**         | `⌥ + Arrow Keys`                 |
| **Command Palette (Find any command)** | `⌘ + Shift + P`                  |
| **Search Terminal Output**             | `⌘ + F`                          |
| **Open Settings**                      | `⌘ + ,`                          |
| **Quick Command Menu**                 | `⌥ + Q` (if plugin is installed) |
## Neovim Shortcuts Cheat Sheet

Since you’re managing K8s configs, these are the "power user" motions you’ll need most.

**Deleting & Cleaning**

| **Action**                             | **Shortcut**                      |
| -------------------------------------- | --------------------------------- |
| **Delete everything in the file**      | `ggdG` (Go to top, delete to end) |
| **Delete current line**                | `dd`                              |
| **Delete from cursor to end of line**  | `D` or `d$`                       |
| **Delete current word**                | `dw`                              |
| **Clear line but stay in Insert mode** | `S`                               |

**Moving Through Text** 

|**Action**|**Shortcut**|
|---|---|
|**Jump to top / bottom**|`gg` / `G`|
|**Go to line number (e.g., 42)**|`42G` or `:42`|
|**Move by page Up / Down**|`Ctrl + u` / `Ctrl + d`|
|**Jump to matching bracket `(`, `[`, `{`**|`%` (Great for nested YAML!)|
|**Go to start / end of line**|`0` / `$`|

**Searching**

| **Action**                           | **Shortcut**            |
| ------------------------------------ | ----------------------- |
| **Search forward / backward**        | `/pattern` / `?pattern` |
| **Next / Previous match**            | `n` / `N`               |
| **Search word under cursor**         | `*`                     |
| **Search and Replace (Entire File)** | `:%s/old/new/g`         |
| **Clear search highlighting**        | `:noh`                  |

## Linux Text Processing (Config Refresher)

These allow you to inspect those Kubernetes YAMLs or logs without ever opening the file.

### **Grep** (The Finder)

- **Find a key in a file:** `grep "image:" deployment.yaml`
    
- **Show 3 lines of context after match:** `grep -A 3 "containers:" pod.yaml`
    
- **Recursive search in directory:** `grep -r "app: frontend" ./manifests`
    
- **Case-insensitive search:** `grep -i "error" log.txt`
    

### **Sed** (The Stream Editor)

- **View specific line range:** `sed -n '10,20p' config.yaml` (Prints lines 10-20)
    
- **Delete lines 1-5 from output:** `sed '1,5d' file.txt`
    
- **Quick in-place swap:** `sed -i 's/v1/v2/g' kustomization.yaml`
    

### **Others (The Quick Look)**

- **View only the first/last few lines:** `head -n 10` / `tail -n 10`
    
- **Real-time log monitoring:** `tail -f /var/log/messages`
    
- **Extract a specific column:** `awk '{print $1}'` (e.g., `kubectl get pods | awk '{print $1}'` to get just names)
    
- **Sort and unique values:** `sort | uniq -c` (Useful for counting errors in logs)

## Tabby Terminal: macOS Shortcut Cheat Sheet

Since you are on a Mac, your primary modifier is **Command (⌘)** or **Option (⌥)**.

|**Action**|**Shortcut**|
|---|---|
|**New Tab**|`⌘ + T`|
|**Close Tab/Pane**|`⌘ + W`|
|**Split Pane Vertically**|`⌘ + D`|
|**Split Pane Horizontally**|`Shift + ⌘ + D`|
|**Switch Focus Between Panes**|`⌥ + Arrow Keys`|
|**Command Palette (Find any command)**|`⌘ + Shift + P`|
|**Search Terminal Output**|`⌘ + F`|
|**Open Settings**|`⌘ + ,`|
|**Quick Command Menu**|`⌥ + Q` (if plugin is installed)|

### The "I just want the value" commands:

- **Find a specific image version in a folder of YAMLs:**
    
    Bash
    
    ```
    grep -r "image:" . | awk '{print $2}' | sort | uniq
    ```
    
- **Check the resource limits for all containers in a file:**
    
    Bash
    
    ```
    sed -n '/resources:/,/}/p' deployment.yaml
    ```
    
- **Extract just the names of your pods (clean list):**
    
    Bash
    
    ```
    kubectl get pods --no-headers | awk '{print $1}'
    ```

