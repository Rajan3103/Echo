# Voice

In the installed app, the first-run setup downloads the voice files and the window uses voice by itself. The commands below are
for running from source; with the installed app, use `EchoConsole.exe` instead of `python main.py`.

## Start

```powershell
.venv\Scripts\python -m pip install -r requirements-voice.txt
.venv\Scripts\python main.py --setup-voice   # once: downloads about 210 MB into desktop_agent\models
.venv\Scripts\python main.py --voice
```

Say "Hey Jarvis" and then your request, in one go or after the chime. Or hold Ctrl+Alt+V while you talk; this works in any
app. You can also type, as in text mode. Add `--dry-run` to try it without real actions.

- **Follow-ups:** after an answer Echo listens for 6 more seconds without the wake word. Any voice counts, including the TV;
  set `FOLLOW_UP_SECONDS=0` to turn it off. "That's all", "never mind" or "thank you" ends the conversation.
- **Interrupting:** say "Hey Jarvis" or press Ctrl+Alt+V while Echo speaks. Loud speakers can drown you out. Then lower
  `VOICE_VOLUME`, use headphones or use the key.
- **Confirmations:** Echo reads the action aloud and waits for a spoken or typed "yes", 15 seconds in total. Long actions
  must be read on screen and answered by typing. Echo can't tell whose voice says yes.
- **Emergency stop:** Ctrl+Alt+X also silences Echo. Type `/resume` to continue.

## Privacy

Wake word, transcription and speech all run on this laptop. Audio stays in memory and is never saved or sent. Until the wake
word or the key, nothing is transcribed. With `AI_PROVIDER=openai`, the *text* of your requests goes to OpenAI; with Ollama
running locally it doesn't leave the laptop.

## Problems

| Problem | What to do |
|---|---|
| No microphone, or the wrong one | `python main.py --list-audio`, then set `AUDIO_INPUT` in `.env` |
| "Only delivers silence" | Windows Settings > Privacy & security > Microphone, and the mute switch |
| Wakes up by itself / doesn't wake up | Raise / lower `WAKE_THRESHOLD` in steps of 0.1 |
| Misunderstands you | `WHISPER_MODEL=small.en`, then `--setup-voice` again |
| Cuts you off | Raise `SILENCE_SECONDS` |

Delays are shown after each answer and logged in `logs/voice.jsonl`, as numbers only:

| Field | Meaning |
|---|---|
| `wake_seconds` | From the audio that contained the wake word to reacting to it |
| `speech_seconds` | How much speech was heard |
| `silence_seconds` | Waiting to be sure you finished; about `SILENCE_SECONDS` |
| `transcribe_seconds` | Whisper |
| `think_seconds` | The AI and its tools, including any wait for your confirmation |
| `voice_seconds` | Until the first sound of the answer |
| `total_seconds` | From your last word to that first sound |

## Training "hey echo"

There is no ready-made "hey echo" model, but openWakeWord can train one from computer-generated voices. You don't record
anything. Training only works on Linux, so use Google Colab from Windows.

1. Open the
   [openWakeWord training notebook](https://colab.research.google.com/drive/1q1oe2zOyZp7UsB3jJiQ1IFn8z5YfjwEb?usp=sharing)
   and choose Runtime > Change runtime type > T4 GPU. The authors expect it to take under an hour.
2. Enter `hey echo` as the target phrase and listen to the sample. If it sounds wrong, spell it by sound, such as
   `hey eck oh`.
3. Run all cells and download the `.onnx` file. The `.tflite` file doesn't work on Windows.
4. Save it as `desktop_agent\models\wake\hey_echo.onnx` and set in `.env`:
   ```
   WAKE_WORD=models/wake/hey_echo.onnx
   ```
   Echo takes the phrase from the file name, so keep it `hey_echo.onnx`.
5. Test it for a day with `--dry-run`, and adjust `WAKE_THRESHOLD`.

"Hey echo" is short and "echo" is an everyday word, so expect more false alarms than with "hey jarvis". An Amazon Echo in the
room may react too. For a better model, use the
[detailed notebook](https://github.com/dscripka/openWakeWord/blob/main/notebooks/automatic_model_training.ipynb) on Colab or
Linux, and change these settings:

```yaml
target_phrase: ["hey echo"]
model_name: "hey_echo"
n_samples: 50000          # the authors recommend at least 20,000
steps: 50000
target_false_positives_per_hour: 0.2
custom_negative_phrases: ["echo", "hey", "hey there", "hey gecko", "hey eco", "let go", "hello"]
```

It then runs three steps: `train.py --training_config my_model.yaml` with `--generate_clips`, `--augment_clips` and
`--train_model`. The result is `my_custom_model/hey_echo.onnx`.

## Licences

openWakeWord's ready-made models are CC BY-NC-SA 4.0, so for non-commercial use only. Check the training data licences before
using your own model commercially. Piper is GPL, and each Piper voice has its own licence.
