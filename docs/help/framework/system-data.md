# Systems, Environments and Login

`workspace/Data/systemData.json` defines every system the framework can test:

```json
{
  "systems": {
    "GOOGLE": {
      "dev": { "base_url": "https://www.google.com", "logged_in_check": "textarea[name='q']" }
    },
    "MYAPP": {
      "dev": {
        "base_url": "https://myapp.example.com",
        "logged_in_check": "h1:has-text('Dashboard')",
        "loginType": "urlEmbed",
        "username_env": "MYAPP_DEV_USERNAME",
        "password_env": "MYAPP_DEV_PASSWORD",
        "login_pre": { "type": "steps", "path": "../Tests/MYAPP/auth/login.json" }
      }
    }
  }
}
```

| Key | Required | Meaning |
|---|---|---|
| `base_url` | yes | Opened first; page `path` values are appended to it. |
| `logged_in_check` | yes | Selector that is visible only when logged in. If visible after opening `base_url`, login is skipped (public sites need nothing else). |
| `login_pre` | no | Login steps file (same step format as a test case), relative to the workspace. |
| `username_env` / `password_env` | no | Names of the `.env` variables holding the credentials. |
| `loginType: "urlEmbed"` | no | Send the credentials as HTTP authentication. |
| `token_wait_seconds` | no | After signing in, the longest wait for the site's `token` in local storage (saved as `DICT.authToken`). 5 when not given; `0` for a site without one. The token is read as soon as it is there and stays the same for `token_settle_seconds`. |
| `token_settle_seconds` | no | How long the token must stay unchanged before it is read (2 when not given). Set it to `token_wait_seconds` for a fixed wait, as before. |

Browsers of tests that run in parallel start 3-9 s apart, so they don't all sign in at the same moment; tests one at a time start at once. `browserStartStagger` in `.env` changes it (`"2-5"`, or `0` for none).

A reusable test case with its own `"env"` signs in to that environment's `base_url` with that environment's login, as its credentials already were.

## Adding a system

1. Add the system and environment to `systemData.json`.
2. Add credentials to `.env` under the names you chose (never in JSON).
3. Create pages in **Generator → Pages** and tests in **Generator → Test cases**. The folders `Pages/<SYSTEM>` and `Tests/<SYSTEM>/MasterRegressionSuite` are created on first save.
4. The system appears in the Control tab after a page refresh.

## Environment selection

The Control tab's **Environment** applies to test cases without their own `"env"`. A test case with `"env": "dev"` always uses `dev`.
