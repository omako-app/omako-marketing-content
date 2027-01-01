# Status updates without the Sunday scramble

- **ID:** W01-D02-YT-D
- **Format:** Horizontal demo · 1920 × 1080, 16:9, 30 fps
- **Phase:** Problem & Pain Awareness
- **Pillar:** Client communication
- **Target runtime:** 1:16 (about 72 seconds of narration, followed by an end-card hold)
- **Voiceover:** Gemini TTS `Kore`; calm, natural pacing, with brief pauses between thoughts.
- **Fictional workspace disclaimer:** Studio Kora, Verve Botanics, Rohan, Priya and all workspace data, including sample contacts, amounts and tax IDs if visible, are fictional and for illustration only. Keep “Fictional workspace” on screen for the demonstration.
- **Production dependency:** Client kickoff checklist · W01-D05-TPL (`templates/W01-D05-TPL/`). Replace the link placeholder after that asset has a public URL; verify access before publishing. Source: Omako documentation, Projects Overview and Client Approvals. The recap is written outside Omako and is not sent in this demo.

## YouTube chapters

0:00 Find the status in one place  
0:13 Open the project overview  
0:29 Check what is awaiting approval  
0:42 Write a three-line recap  
1:02 Start with the kickoff checklist

## Scene-by-scene

| Time | Chapter | Visual / Screen Action | Voiceover (VO) |
| --- | --- | --- | --- |
| 0:00–0:13 | Find the status in one place | Start with three quiet overlays labeled “Email,” “Chat” and “Files.” Cut to Projects → Verve Botanics — Brand refresh. Hold the title and fictional-workspace badge. | If your weekly client update starts with a search through chat, email, and files, try starting with the project instead. Here is a fictional brand refresh in Omako. |
| 0:13–0:29 | Open the project overview | On Overview, highlight the milestone summary. Show Brand direction as complete and Label concepts as in progress. Keep both names legible together. | On the project overview, Rohan checks the milestone summary. Brand direction is complete. Label concepts are still in progress. That tells him what moved forward and what still needs a closer look. |
| 0:29–0:42 | Check what is awaiting approval | Open Approvals and highlight the Label concepts milestone with no approval on record. Cut to its v2 submission under Revisions. Lower third: “Decision owner: Priya.” | Next, he checks approvals. There is no approval recorded for label concepts. The version he shared for review is version two, and Priya is the contact he is waiting to hear from. |
| 0:42–1:02 | Write a three-line recap | Cut to a separate note headed “Weekly recap — draft.” Reveal three lines one at a time: “Done: Brand direction”; “Waiting: Priya’s decision on label concepts v2”; “Next: Confirm the handoff after approval.” Do not show a send action. | In a separate note, he writes three lines. Done: brand direction. Waiting: your decision on label concepts, version two. Next: I will confirm the handoff after your approval. He can review that recap before sharing it in his usual channel. |
| 1:02–1:16 | Start with the kickoff checklist | End card: “Client kickoff checklist” and “Download from the description.” Leave room for closed captions. | Try the same three lines on your next project. Download the client kickoff checklist from the description, so you know who can approve the work from day one. |

## Full continuous voiceover script

```text
If your weekly client update starts with a search through chat, email, and files, try starting with the project instead. Here is a fictional brand refresh in Omako.

On the project overview, Rohan checks the milestone summary. Brand direction is complete. Label concepts are still in progress. That tells him what moved forward and what still needs a closer look.

Next, he checks approvals. There is no approval recorded for label concepts. The version he shared for review is version two, and Priya is the contact he is waiting to hear from.

In a separate note, he writes three lines. Done: brand direction. Waiting: your decision on label concepts, version two. Next: I will confirm the handoff after your approval. He can review that recap before sharing it in his usual channel.

Try the same three lines on your next project. Download the client kickoff checklist from the description, so you know who can approve the work from day one.
```

## YouTube publishing

**Rendered assets:** [MP4](output/W01-D02-YT-D.mp4) · [SRT captions](output/W01-D02-YT-D.srt) · [Contact sheet](output/contact-sheet.png)

To rebuild, use Node.js, Chrome, FFmpeg, and Python with NumPy and Pillow. Run `node render.mjs /absolute/path/to/kore.wav` with the saved 24 kHz mono narration. The renderer applies a pitch-preserving tempo adjustment, adds an original ambient bed, and never calls the TTS API.

**Title:** Status updates without the Sunday scramble | Omako demo

**Description**

Use a project overview and its approval records to write a short client update. Follow Rohan as he separates what’s done, what’s waiting on a decision, and what happens next. All names and workspace data in this demonstration are fictional.

Download the client kickoff checklist from the description.  
Client kickoff checklist: [public download URL for W01-D05-TPL]  
Explore Omako: https://omako.app

0:00 Find the status in one place  
0:13 Open the project overview  
0:29 Check what is awaiting approval  
0:42 Write a three-line recap  
1:02 Start with the kickoff checklist

**Tags:** Omako, freelancer client updates, project status recap, client approvals, freelancer workflow

## Reviewed captions and accessibility

- [x] Proofed captions against the final audio, including “Omako,” “Rohan,” “Priya,” and “label concepts, version two.” Reviewed the punctuation of the three recap lines.
- [x] Synced captions and chapter cuts to the final export. Kept the lower caption area clear of milestone names, recap text and the end-card message.
- [x] Identified completed and awaiting decisions with words, not colour alone. Read all three recap lines in the voiceover.
- [x] Inspected the fictional-workspace label and checked the imagery for private information.
- [ ] Verify the published download link in a signed-out window before scheduling.
