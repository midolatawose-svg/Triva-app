# Trivia Quiz App

A desktop trivia quiz application built with **Python** and **Tkinter**.
It retrieves multiple-choice questions from the **Open Trivia Database
(OpenTDB)** and lets you choose a topic, difficulty, and number of
questions before starting.

## Features

-   **Home screen:** Choose a trivia topic, difficulty, and question
    count before starting.
-   **Live question data:** Questions are downloaded from the Open
    Trivia Database API.
-   **Multiple-choice questions:** Each question has shuffled answer
    options.
-   **Question images:** The app attempts to find images for every Easy
    question and approximately half of Medium questions. Hard questions
    are text-only.
-   **Image sources:** Images are searched through Wikimedia Commons
    first, with Openverse as a fallback. Image credits are displayed
    when available.
-   **Answer feedback:** Correct answers are marked with a green tick;
    incorrect answers are marked with a red cross. The correct answer is
    highlighted.
-   **Falling-symbol animation:** Green ticks fall for correct answers
    and red crosses for incorrect answers.
-   **Automatic progression:** The app counts down for five seconds
    after an answer and then advances automatically.
-   **Next button:** You can also use the circular Next control to move
    on before the countdown finishes.
-   **Score and results:** Your score is updated during the quiz, and a
    results screen shows your final score and percentage.
-   **Play again:** Return to the home screen to start another quiz.
-   **Responsive layout:** The question screen keeps its Next control
    docked at the bottom of the window.
-   **Sky-themed home screen:** The home screen includes clouds,
    colourful balloons, and a dark-blue settings panel.

## Requirements

-   Python 3
-   `requests`
-   `Pillow` (optional, but required to display question images)

The quiz itself can still run without Pillow; question pictures will be
skipped.

## Installation

Open a terminal in the folder containing the Python file and install the
packages:

``` bash
python -m pip install requests pillow
```

If you only want to run the quiz without question images, install
Requests:

``` bash
python -m pip install requests
```

## Run the application

Save the program as `trivia_app_sky_balloons.py`, open a terminal in
that folder, and run:

``` bash
python trivia_app_sky_balloons.py
```

## How to use

1.  Open the application.
2.  On the home screen, choose a topic. Select **Any Topic** to include
    questions from all available categories.
3.  Choose a difficulty: **Any Difficulty**, **Easy**, **Medium**, or
    **Hard**.
4.  Choose how many questions to answer.
5.  Select **START QUIZ**.
6.  Wait while the app retrieves the questions.
7.  Read each question and select one of the answer buttons.
8.  Review the feedback and falling tick or cross animation.
9.  Select the circular Next button to continue immediately, or wait for
    the five-second countdown.
10. At the end, review your score and select **PLAY AGAIN** to start
    another quiz.

## APIs and online services

### Open Trivia Database

The app uses the Open Trivia Database API for trivia categories and
questions:

-   API base: <https://opentdb.com>
-   Questions endpoint: `https://opentdb.com/api.php`
-   Categories endpoint: `https://opentdb.com/api_category.php`

No API key is required by the application.

### Wikimedia Commons

The app searches Wikimedia Commons for question-related images and
requests image information and attribution metadata:

-   API: <https://commons.wikimedia.org/w/api.php>

### Openverse

If a suitable image cannot be retrieved from Wikimedia Commons, the app
tries Openverse:

-   Image search API: <https://api.openverse.org/v1/images/>

Image availability depends on internet access and the search results
returned by these services. Some questions may not have a suitable
image.

## Main technologies and Python modules

  -----------------------------------------------------------------------
  Technology / module                 Purpose
  ----------------------------------- -----------------------------------
  Python                              Main programming language

  Tkinter                             Desktop graphical user interface

  `ttk`                               Styled dropdown controls

  Requests                            Sends HTTP requests to the online
                                      APIs

  Pillow (`PIL`)                      Opens, resizes, and displays
                                      question images

  `threading`                         Runs network requests in background
                                      threads so the interface can remain
                                      responsive

  `json`                              Reads JSON data returned by the
                                      APIs

  `html`                              Decodes HTML entities in question
                                      and answer text

  `random`                            Shuffles answers and varies the
                                      home-screen decorations and
                                      animation

  `math`                              Calculates smooth balloon movement

  `re`                                Cleans question text and image
                                      attribution metadata

  `urllib.parse`                      Decodes URL-encoded API question
                                      data

  `io.BytesIO`                        Allows downloaded image bytes to be
                                      opened by Pillow
  -----------------------------------------------------------------------

## Troubleshooting

### The application says that it cannot connect

-   Check that your computer is connected to the internet.
-   Try again after a short wait.
-   The Open Trivia Database may temporarily limit requests or be
    unavailable.

### There are not enough questions

Some topic and difficulty combinations have fewer available questions
than others. Try choosing **Any Difficulty**, selecting **Any Topic**,
or requesting fewer questions.

### Question images do not appear

-   Install Pillow with `python -m pip install pillow`.
-   Check your internet connection.
-   Some questions may not have suitable images available from Wikimedia
    Commons or Openverse.
-   The quiz can still be played without images.

### The `pip` command is not recognised

Use Python to run pip:

``` bash
python -m pip install requests pillow
```

If `python` is not recognised either, check that Python is installed and
added to your system PATH.

## Notes and limitations

-   Questions and categories require an internet connection.
-   The app requests multiple-choice questions from OpenTDB.
-   The app does not require an OpenTDB API key.
-   Question images are optional and depend on third-party image search
    results.
-   The falling-symbol overlay uses a Windows colour-key transparency
    feature where supported. Other platforms use the app's fallback
    animation, which may not have the same transparency appearance.
-   The app does not save quiz scores or question history between runs.

## Credits

-   Trivia questions: [Open Trivia Database](https://opentdb.com/)
-   Image search: [Wikimedia Commons](https://commons.wikimedia.org/)
    and [Openverse](https://openverse.org/)

The home screen identifies Open Trivia Database as the question source
and displays its **CC BY-SA 4.0** attribution.
