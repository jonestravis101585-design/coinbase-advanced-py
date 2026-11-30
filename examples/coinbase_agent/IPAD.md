# Check your Coinbase connection from iPad

Safari is the touch interface. A private GitHub Codespace runs Python and signs the requests. This setup uses Coinbase Advanced Trade with a View-only key. It checks access without an OpenAI key, model usage or a running laptop.

## 1. Check your GitHub allowance

In Safari, sign in to your **personal** GitHub account. Go to **Settings → Billing & licensing → Usage** and check your remaining Codespaces compute and storage. If you have no payment method, GitHub blocks use when the included quota is exhausted. If you have a payment method, go to **Budgets and alerts** and verify a personal **Codespaces** product budget of **$0** with **Stop usage when budget limit is reached** enabled. Continue only when your remaining allowance and overage block are confirmed. The setup script cannot inspect your billing settings. [GitHub billing](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces) · [Budget settings](https://docs.github.com/en/billing/how-tos/set-up-budgets)

## 2. Open the branch in Safari

1. Open the [Codespace creation form for this branch](https://github.com/codespaces/new?hide_repo_select=true&repo=1452065640&ref=codex%2Fcoinbase-account-agent). Check that the **Repository** ends in `jonestravis101585-design/coinbase-advanced-py`, the **Branch** is `codex/coinbase-account-agent`, the owner paying for it is your personal account and the **Machine type** is **2-core**. Tap **Create codespace**. Choose the browser editor if prompted. For later sessions, reopen the same workspace from [Your codespaces](https://github.com/codespaces).
2. In the web editor, open **☰ → Terminal → New Terminal**. In the terminal, paste the command below and press **Return**. It prepares a Python environment, installs the repository's pinned Coinbase SDK dependencies, and starts the private key prompt.

   ```bash
   bash examples/coinbase_agent/start-ipad.sh
   ```

3. Wait until the terminal displays **Hidden input is ready**. Keep the terminal open. If the editor shows a shell prompt instead, run the launcher again before pasting any private information.

## 3. Enter a View-only key privately

1. In a separate Safari tab, follow [Coinbase's Secret API Key instructions](https://docs.cdp.coinbase.com/coinbase-app/authentication-authorization/api-key-authentication). Use a dedicated **ECDSA (ES256)** key for your existing Coinbase account and intended portfolio. Select **View** only. Leave **Trade** and **Transfer** off. If the key requires an IP allowlist, Coinbase sees the Codespace's outbound IP. That address can change on restart.
2. On your iPad, copy the complete key JSON, including its opening and closing braces. If you downloaded it, keep the original private. In **Files**, preview the JSON and select and copy its text. If the preview cannot select text, a local **Shortcuts** workflow with **Select File → Get Text from Input → Copy to Clipboard** can copy it without uploading it.
3. Return to the terminal showing **Hidden input is ready**. Paste the JSON there. Press **Return**, type **DONE**, then press **Return**. Input stays invisible during this step, including the word DONE. The terminal prints a fresh 12-digit **session code**. Copy that code to replace the key on your clipboard. The process holds the credentials in memory for this run. Keep the JSON out of the web form, shell command line, chat, repository and GitHub settings.

## 4. Tap Check connection

1. In the editor's lower panel, tap **Ports** (possibly under **…**). Locate **8765**. If it is missing, choose **Forward a Port**, enter **8765** and press **Return**. Confirm that **Visibility** is **Private**. Open its **Forwarded Address** in a new Safari tab using the link or globe icon. Use the same signed-in GitHub account. [GitHub port forwarding](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace)
2. Enter the **session code** and tap **Check connection**. **Connected** means Coinbase confirmed View-only permissions and answered a request for up to one account. An empty list is reported separately. The page displays the result without showing account identifiers or balances.
3. If the page says **Check incomplete** for permissions, stop the process and restart with a View-only key. If it says **Coinbase denied access**, check the key's status, selected portfolio and IP restrictions. A session code expires when the Python process ends.

## 5. End the session

In Safari, open [Your codespaces](https://github.com/codespaces), tap **…** beside this workspace, then **Stop codespace**. This ends the agent process, discards its in-memory credentials and stops compute use. Simply closing a tab can leave compute running until the idle timeout. Retained storage, including the container, counts while stopped. When finished with this workspace, you can delete it after saving any work you want to keep. The setup files are on the repository branch. [GitHub stop and restart instructions](https://docs.github.com/en/codespaces/developing-in-a-codespace/stopping-and-starting-a-codespace)

The tablet interface provides only the connection check. Any later trading interface would need a separate design for exact per-action approval, persistent client order IDs and reconciliation of uncertain submissions before another order.
