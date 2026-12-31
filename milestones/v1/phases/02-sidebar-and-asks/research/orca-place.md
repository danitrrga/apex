# The text to Orca

**Sent on 2026-12-31**, with the owner's yes: https://github.com/stablyai/orca/issues/99633, with a comment on pull request 48817 and one on issue 42069, which had already asked for the second wish. The text went out word for word; added were the links to 44069 and 42069 and two pictures with invented names. The Apex issue that waits for it is danitrrga/apex 147.

Where: a new issue in `stablyai/orca`, with a link to it as a comment on the open pull request 48817, which comes closest. A picture of `bar.html` with invented names goes with it (made when the page is built, so that it shows the real look).

## The text

**Plugins: a line above the chat's message box, and a way to show a chat's tab**

I build a plugin that shows what a group of agents is doing: which step runs, how many agents are done, and whether something waits for me. The panel in the right sidebar works well for the whole picture. Two small things are missing.

**1. A line above the message box of a chat.**
While I write to an agent, I want to see one line about the run that this chat leads, for example "Checkout, step 2: 5 of 8 agents done" with a small mark when an agent has a question. Pull request 48817 adds items in the toolbar of the message box, resolved when the chat opens and after a turn. That is close. What I miss there:
- the full width above the message box, for one line, so it does not end up in "More" when space is tight;
- a push from the worker (as in issue 44069), because a run changes while the chat is idle.

What would be enough: a contribution like `composerBanner` with a fixed small height, at most one for each plugin, that the worker shows, changes and hides for one `sessionId`, and a command that runs on a click. No web page is needed: an icon, a text, a second text on the right and a small coloured mark.

**2. Showing the tab of a chat.**
`agents.list` gives a chat as an agent with `terminalId: null`, and `terminal.focus` takes only terminals. So when I click on an agent in my panel, the plugin can only open its workspace, and in a new workspace the tab in front is an empty terminal beside the chat. A method like `agent.focus({ orcaSessionId })`, with the right that `terminal.focus` needs today, would close that gap.

I am glad to try either in a real plugin and tell you what I see. Thank you for the plugin host: the rest of it did what I needed without a workaround.

## Why these two

- The first is the bar over the message box, which the owner approved (`demo/settled/bar.html`) and which this phase does not build, because Orca has no place for it.
- The second is what the trials found (`trials.md`): the owner asked for a click that "opens the actual tab of the agent that you clicked".
