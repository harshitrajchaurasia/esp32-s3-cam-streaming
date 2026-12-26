# Using the app

![Camera page with all settings open](images/camera-page-settings.png)

## Buttons

| Button | What it does |
|---|---|
| Photo | Saves a picture in the size the video uses |
| Full-size photo | Saves a 1600x1200 picture. The video pauses for a moment |
| Record | Records what you see until you press it again, then saves a video file. Keep the tab open and in front, because browsers slow down hidden tabs |
| Full screen | Only the picture |
| Reload video | Starts the video again if it stopped |
| Smooth | 800x600, best for movement |
| Detail | 1280x720 with better quality, about 7 pictures per second |
| Dark room | Longer exposure and more gain. Brighter, but grainier and slower |

Recording was tested in Edge. Chrome works the same way. Other browsers may differ.

## Picking a size

| Size | Quality number | Pictures per second | KB per picture |
|---|---|---|---|
| 800x600, plain view | 12 | 15 | 16 |
| 800x600, busy view | 12 | 10-11 | 36 |
| 1024x768 | 10 | 7.5 | 38 |
| 1280x720 | 10 | 7.2 | 39 |
| 1600x1200 | 10 | 5.8 | 92 |

Measured close to the router (about -50 dBm). Below about -70 dBm, expect less. With three viewers at 800x600, each one got 13 to 14 in a plain view and about 5 in a busy one.

A view with lots of detail makes bigger files, so it runs slower. If video stutters, raise the JPEG quality number first: 15 or 20 is hard to tell from 12 in a moving picture.

## Basic settings

| Setting | What it does |
|---|---|
| Size | Picture size, for video and normal photos |
| JPEG quality | 5 is the best and biggest, 63 the worst and smallest. 10 to 15 is a good range |
| Brightness, Contrast | Applied after the picture is taken. For a dark room, exposure and gain help more |
| Colour strength | -2 is pale, 2 is strong |
| Light | Fixes the colours for one kind of light. Useful if automatic keeps changing its mind |
| Effect | Black and white, sepia and so on |
| Mirror, Flip | Turn on both if the camera is mounted upside down |

## Advanced settings

| Setting | What it does |
|---|---|
| Automatic exposure | The camera decides how long to collect light. Turn it off to set it by hand |
| Darker or lighter | Shifts what automatic exposure aims for. Try 1 or 2 if a bright window makes faces dark |
| Night mode | Allows longer exposure. Movement gets blurry |
| Manual exposure | Only with automatic exposure off. Lower is darker and freezes movement |
| Automatic gain | The camera amplifies a weak signal. More gain means more grain |
| Automatic gain limit | How far automatic gain may go. Raise it in the dark |
| Manual gain | Only with automatic gain off |
| Automatic white balance | Keeps white looking white. Leave it on unless you need fixed colours |
| Lens shading correction | Evens out dark corners |
| Repair black or white pixels | Hides single broken pixels |
| Test pattern | Colour bars made by the sensor. If these look right but the picture doesn't, the problem is the lens or the light, not the wiring |
| Camera clock | 12 MHz is a good start. 8 MHz is slower but copes better with bad Wi-Fi. 16 or more often makes video stutter |

**Reset picture settings** brings everything back.

## "Wi-Fi is struggling"

Now and then this board loses most of its Wi-Fi packets for a while. The app notices, runs the camera at 8 MHz and shows this message. It tries your setting again after two minutes, then waits longer each time that fails. If you see it often, set the camera clock to 8 yourself.

If your video stops because three other viewers joined, press **Reload video**. When nobody is watching any more, the page starts it again by itself.

## Getting the best picture

- Light helps more than any setting. In a dim room the picture gets grainy whatever you do.
- If everything is slightly blurry, the lens may need focusing. On many OV2640 modules it turns, though it can be held by a drop of glue. Turn it gently, a little at a time, while watching the video.
- Wipe the lens, and check for a protective film.
- For a mostly still view, use 1600x1200 and quality 6 to 10 and accept 4 to 6 pictures per second.
