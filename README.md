# Audiobookshelf Enhanced

English | [Русский](README.ru.md)

Enhanced fork of [wolffshots/hass-audiobookshelf](https://github.com/wolffshots/hass-audiobookshelf). It keeps the `audiobookshelf-enhanced` integration domain so an existing Enhanced install, its config entry, entities and history survive an in-place upgrade.

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)

[![pre-commit][pre-commit-shield]][pre-commit]
[![Black][black-shield]][black]

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge)](https://github.com/hacs/integration)
[![Project Maintenance][maintenance-shield]][user_profile]
[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

## This component will set up the following general sensors:

| Entity                                  |  Type    | Description                                            |
| --------------------------------------- | -------- | ------------------------------------                   |
| `sensor.audiobookshelf_open_sessions`   | `sensor` | Number of open audio sessions                          |
| `sensor.audiobookshelf_recent_sessions` | `sensor` | Number of open audio sessions updated in the last two minutes |
| `sensor.audiobookshelf_libraries`       | `sensor` | Number of libraries on the server                      |
| `sensor.audiobookshelf_users`           | `sensor` | Number of users on the server                          |
| `sensor.audiobookshelf_users_online`    | `sensor` | Number of online users on the server                   |
| `sensor.audiobookshelf_auth_sessions`   | `sensor` | Number of active authentication sessions for the configured user (requires Audiobookshelf v2.36.0+, otherwise `unknown`) |
| `sensor.audiobookshelf_current_sessions` | `sensor` | Number of open playback sessions; the full list is in the `active_sessions` attribute |

## It also adds the following library specific sensors (for each library that it finds during setup):
| Entity                                       | Type     | Description                                        |
| -------------------------------------------- | -------- | -------------------------------------------------- |
| `sensor.audiobookshelf_<library>_items`      | `sensor` | Number of items in the library                     |
| `sensor.audiobookshelf_<library>_duration`   | `sensor` | Total playable content in the library, shown in hours by default |
| `sensor.audiobookshelf_<library>_size`       | `sensor` | Total disk space used by the library, shown in GB by default |

`recent sessions` counts open sessions the server updated in the last two minutes, which is as close to "currently playing" as the API allows — Audiobookshelf reports no playing or paused flag. It compares your Home Assistant clock against timestamps from the Audiobookshelf server, so if the two drift more than two minutes apart it can read zero while people are listening. Keep both on NTP.

A library created on the server gets its sensors automatically, at the next update. A library removed from the server leaves its sensors behind as `unavailable`; delete them from the entity registry if you want them gone.

## Current sessions

`sensor.audiobookshelf_current_sessions` reports the number of open playback
sessions and carries the sessions themselves in the `active_sessions`
attribute. Each entry contains the username, title, author, narrator, series,
`cover_url`, current and total time, progress, device and `last_update`. These
are the same names the original Enhanced fork used, so its Lovelace templates
can be reused.

## Author and series sensors

For every book library the integration creates one sensor per author and one
per series, for example `sensor.audiobookshelf_author_frank_herbert` and
`sensor.audiobookshelf_series_dune`. The state is the number of books; the
`books` attribute contains title, author, narrator, series, `cover_url`,
`duration_minutes`, `progress_minutes` and `book_id`. Author sensors also expose
`author_name`, and series sensors expose `series_name`. `progress_minutes` is
the listening progress of the account the API key belongs to.

Sensors are added automatically when a new author or series appears. If a
group disappears from the server its entity becomes `unavailable` rather than
being deleted. Podcast libraries are skipped. Audiobookshelf's minified item
API joins author and series names with commas; a name that itself contains a
comma cannot be distinguished from multiple names.

## Cover cache

The `cover_url` attributes point at
`/local/images/abs_covers/<hash>.<extension>`. The integration downloads each
cover once into `<config>/www/images/abs_covers` and reuses the file on later
polls and after restarts; only covers that do not exist yet are fetched. Cover
downloads run in the background, so setup and polls are never held open waiting
for image files; on the first run the files appear as the task progresses. This
is also the filename scheme the original Enhanced fork used, so its existing
cache is reused. Covers are not removed automatically. Delete a file to force
it to be downloaded again, for example after replacing a cover whose path did
not change. `/local/...` is served from the `www` directory in your Home
Assistant configuration directory.

## Optional: update notifications

Audiobookshelf does not report available updates through its own API, so this is **off by default**. Turning on **Check GitHub for new Audiobookshelf releases** under **Configure** adds an `update.audiobookshelf_server` entity that compares the version your server reports against the latest published release, checking once an hour.

This is the only thing the integration does that leaves your network. Left off, no update entity is created and no external request is ever made.

## Actions

### `audiobookshelf-enhanced.remove_my_progress`

Removes listening progress from every book whose series name matches the text you give it. **This cannot be undone.**

| Field         | Required | Description                                                                              |
| ------------- | -------- | ---------------------------------------------------------------------------------------- |
| `series_name` | yes      | Matched as a substring against each book's series name, ignoring case. Cannot be blank.  |

Two things are worth knowing before using it:

- It removes progress for **the account the API key belongs to**, not for the Home Assistant user calling the action. The name is misleading in that respect.
- The match is a substring, so `Dune` also matches `Dune Chronicles`. Give as much of the series name as you can.

It walks every item in every library, so it can take a while on a large server. Podcast libraries are unaffected.

## Examples

![Example of sensors on device](docs/hass-audiobookshelf-enhanced-example.png)
![Example of author and series sensors](docs/hass-audiobookshelf-enhanced-example2.png)

## Lovelace card examples

### Standard cards
![Example in UI](docs/hass-audiobookshelf-enhanced-UI-simple-example.png)


<details>
<summary>📝 Click to show the code</summary>

```yaml
type: vertical-stack
cards:
  - type: conditional
    conditions:
      - entity: sensor.audiobookshelf_current_sessions
        state_not: "0"
    card:
      type: markdown
      content: >
        {% if states('sensor.audiobookshelf_current_sessions')|int > 0 and
        states.sensor.audiobookshelf_current_sessions.attributes.active_sessions
        %} {% set session =
        states.sensor.audiobookshelf_current_sessions.attributes.active_sessions[0]
        %} {% set progress = session.progress_percentage|float %}

        <div style="display: flex; align-items: center; gap: 20px; padding:
        16px; background: linear-gradient(135deg, rgba(40,40,50,0.95) 0%,
        rgba(30,30,40,0.95) 100%); border-radius: 16px; border: 1px solid
        rgba(255,255,255,0.1); box-shadow: 0 8px 32px rgba(0,0,0,0.3);">
          <div>
            <img src="{{ session.cover_url }}"
                 alt="Cover: {{ session.title }}"
                 style="width: 140px; height: 140px; border-radius: 12px; object-fit: cover; box-shadow: 0 4px 20px rgba(0,0,0,0.4);">
          </div>
          <div style="flex: 1;">
            <div style="font-size: 1.3em; font-weight: bold; color: #fff; margin-bottom: 6px; line-height: 1.2;">
              📖 {{ session.title }}
            </div>
            <div style="font-size: 1em; color: #aaa; margin-bottom: 4px;">
              ✍️ {{ session.author }}
            </div>
        {% if session.series and session.series|trim %} <div style="font-size:
        0.9em; color: #888; margin-bottom: 12px;">
          📚 {{ session.series }}
        </div> {% endif %}
            <div style="margin-top: 20px;">
              <div style="font-size: 0.9em; font-weight: bold; color: #4a9eff; margin-bottom: 4px;">
                ⏳ {{ "%.1f"|format(progress) }}%
              </div>
              <div style="height: 6px; background: rgba(255,255,255,0.1); border-radius: 3px; overflow: hidden;">
                <div style="height: 100%; width: {{ progress }}%; background: linear-gradient(90deg, #4a9eff 0%, #2979ff 100%); border-radius: 3px;"></div>
              </div>
              <div style="display: flex; justify-content: space-between; font-family: monospace; font-size: 0.85em; color: #ccc; margin-top: 6px;">
                <span>▶️ {{ session.current_time_formatted }}</span>
                <span>⏱️ {{ session.total_duration_formatted }}</span>
              </div>
              <div style="display: flex; justify-content: space-between; font-size: 0.75em; color: #666; margin-top: 8px; padding-top: 8px; border-top: 1px solid rgba(255,255,255,0.1);">
                <span>🎙️ {{ session.narrator if session.narrator else 'Narrator not specified' }}</span>
                <span>👤 {{ session.username if session.username else 'User' }}</span>
              </div>
            </div>
          </div>
        </div> {% else %} <div style="padding: 20px; text-align: center; color:
        #888;">
          No active audiobooks
        </div> {% endif %}

```
</details>

### Mushroom card
![Example in UI](docs/hass-audiobookshelf-enhanced-UI-mushroom-example.png)

> **Requires:** [![Mushroom](https://img.shields.io/badge/HACS-Mushroom-41BDF5)](https://github.com/piitaya/lovelace-mushroom)  
> Mushroom is a set of beautiful card components for Home Assistant. Install it through HACS before using this example.

<details>
<summary>📝 Click to show the code</summary>

```yaml
type: vertical-stack
cards:
  - type: conditional
    conditions:
      - entity: sensor.audiobookshelf_current_sessions
        state_not: "0"
    card:
      type: vertical-stack
      cards:
        - type: markdown
          content: >
            <img src="{{
            states.sensor.audiobookshelf_current_sessions.attributes.active_sessions[0].cover_url
            }}"
                 alt="Book cover"
                 style="width: 140px; height: 140px; border-radius: 12px; object-fit: cover; box-shadow: 0 4px 20px rgba(0,0,0,0.4);">
  - type: custom:mushroom-template-card
    primary: >
      {{state_attr('sensor.audiobookshelf_current_sessions',
      'active_sessions')[0].title}}
    secondary: >
      {{state_attr('sensor.audiobookshelf_current_sessions',
      'active_sessions')[0].author}}
    icon: mdi:book-open-page-variant
    layout: horizontal
    icon_color: deep-purple
  - type: custom:mushroom-template-card
    primary: >
      {{state_attr('sensor.audiobookshelf_current_sessions',
      'active_sessions')[0].series}}
    icon: mdi:bookshelf
    layout: horizontal
    icon_color: blue
  - type: custom:mushroom-template-card
    primary: >
      {{state_attr('sensor.audiobookshelf_current_sessions',
      'active_sessions')[0].current_time_formatted}} /
      {{state_attr('sensor.audiobookshelf_current_sessions',
      'active_sessions')[0].total_duration_formatted}}
    secondary: >
      {{state_attr('sensor.audiobookshelf_current_sessions',
      'active_sessions')[0].progress_percentage|float|round(1)}}%
    icon: mdi:timer-music
    layout: horizontal
    icon_color: green
    card_mod:
      style: |
        ha-card {
          overflow: visible;
        }
        .progress {
          height: 6px;
          background: rgba(0,0,0,0.1);
          border-radius: 3px;
          margin-top: 8px;
          overflow: hidden;
        }
        .progress-bar {
          height: 100%;
          background: linear-gradient(90deg, #4a9eff, #2979ff);
          border-radius: 3px;
        }
      .: >
        const progress = {{ state_attr('sensor.audiobookshelf_current_sessions',
        'active_sessions')[0].progress_percentage|float }};

        this.querySelector('.progress-bar').style.width = `${progress}%`;
```
</details>

### Button card
![Example in UI](docs/hass-audiobookshelf-enhanced-UI-button-card-example.png)

> **Requires:** [![Button Card](https://img.shields.io/badge/HACS-Button_Card-41BDF5)](https://github.com/custom-cards/button-card)  
> Button card is a powerful custom card for building unique buttons with full control over their style and behaviour.


<details>
<summary>📝 Click to show the code</summary>

```yaml
type: custom:button-card
entity: sensor.audiobookshelf_current_sessions
show_entity_picture: false
show_name: false
show_state: false
show_label: true
show_icon: false
aspect_ratio: 2/1
styles:
  card:
    - padding: 16px
    - background: >-
        linear-gradient(135deg, rgba(40,40,50,0.95) 0%, rgba(30,30,40,0.95)
        100%)
    - border-radius: 16px
    - box-shadow: 0 8px 32px rgba(0,0,0,0.3)
    - border: 1px solid rgba(255,255,255,0.1)
label: |
  [[[
    const sessions = entity.attributes.active_sessions;
    if (sessions && sessions.length > 0) {
      const session = sessions[0];
      const progress = session.progress_percentage || 0;
      
      // Build the cover URL
      let coverUrl = '/local/icons/audiobook-default.png';
      if (session.cover_url) {
        coverUrl = session.cover_url.startsWith('/local/') ? window.location.origin + session.cover_url : session.cover_url;
      }
      
      return `
        <div style="display: flex; align-items: center; gap: 20px; height: 100%;">
          <div style="flex: 0 0 140px;">
            <img src="${coverUrl}" style="width: 140px; height: 140px; border-radius: 12px; object-fit: cover; box-shadow: 0 4px 20px rgba(0,0,0,0.4);" />
          </div>
          <div style="flex: 1; display: flex; flex-direction: column; height: 140px;">
            <div style="font-size: 1.3em; font-weight: 700; color: #fff; margin-bottom: 6px; line-height: 1.2;">${session.title}</div>
            <div style="font-size: 1em; color: #aaa; margin-bottom: 4px;">${session.author || ''}</div>
            <div style="font-size: 0.8em; color: #888; margin-bottom: 12px;">${session.series || ''}</div>
            <div style="margin-top: auto;">
              <!-- Listening percentage above the progress bar -->
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                <div style="font-size: 0.85em; font-weight: 600; color: #4a9eff;">${progress.toFixed(1)}%</div>
                <!-- Uncomment to show the word "progress" on the right:
                <div style="font-size: 0.75em; color: #666;">Progress</div>
                -->
              </div>
              <!-- Progress bar -->
              <div style="height: 6px; background: rgba(255,255,255,0.1); border-radius: 3px; margin: 0 0 6px 0;">
                <div style="height: 100%; width: ${progress}%; background: linear-gradient(90deg, #4a9eff 0%, #2979ff 100%); border-radius: 3px;"></div>
              </div>
              <!-- Time -->
              <div style="display: flex; justify-content: space-between; font-size: 0.85em; color: #ccc; font-family: monospace;">
                <span>${session.current_time_formatted || '00:00:00'}</span>
                <span>${session.total_duration_formatted || '00:00:00'}</span>
              </div>
            </div>
          </div>
        </div>
      `;
    }
    return '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #888; font-style: italic;">No active audiobooks</div>';
  ]]]
state:
  - operator: template
    value: |
      [[[ return entity.attributes.session_count > 0 ]]]
    styles:
      card:
        - opacity: "1"
  - operator: default
    styles:
      card:
        - opacity: "0.6"
```

</details>

#### Long titles: add a marquee
![Example in UI](docs/hass-audiobookshelf-enhanced-UI-button-card-example.gif)

How to edit

<details>
<summary>📝 Click to show the code</summary>
replace:

```yaml
          <div style="flex: 1; display: flex; flex-direction: column; height: 140px;">
            <div style="font-size: 1.3em; font-weight: 700; color: #fff; margin-bottom: 6px; line-height: 1.2;">${session.title}</div>
            <div style="font-size: 1em; color: #aaa; margin-bottom: 4px;">${session.author || ''}</div>
            <div style="font-size: 0.8em; color: #888; margin-bottom: 12px;">${session.series || ''}</div>
```

with:

```yaml
            <div style="flex: 1; display: flex; flex-direction: column; height: 140px;">
              <div style="font-size: 1.3em; font-weight: 700; color: #fff; margin-bottom: 6px; line-height: 1.2;">${session.title}</div>
              <div style="font-size: 1em; color: #aaa; margin-bottom: 4px;">${session.author || ''}</div>
              <div style="
            white-space: nowrap;
            animation: marquee 15s linear infinite;
            padding-left: 100%;
            display: inline-block;
          ">
           ${session.series || ''}
          </div>
          <style>
            @keyframes marquee {
              0% { transform: translateX(0); }
              100% { transform: translateX(-100%); }
            }
          </style>
```
</details>

Complete card example


<details>
<summary>📝 Click to show the code</summary>

```yaml
type: custom:button-card
entity: sensor.audiobookshelf_current_sessions
show_entity_picture: false
show_name: false
show_state: false
show_label: true
show_icon: false
aspect_ratio: 2/1
styles:
  card:
    - padding: 16px
    - background: >-
        linear-gradient(135deg, rgba(40,40,50,0.95) 0%, rgba(30,30,40,0.95)
        100%)
    - border-radius: 16px
    - box-shadow: 0 8px 32px rgba(0,0,0,0.3)
    - border: 1px solid rgba(255,255,255,0.1)
label: |
  [[[
    const sessions = entity.attributes.active_sessions;
    if (sessions && sessions.length > 0) {
      const session = sessions[0];
      const progress = session.progress_percentage || 0;
      
      // Build the cover URL
      let coverUrl = '/local/icons/audiobook-default.png';
      if (session.cover_url) {
        coverUrl = session.cover_url.startsWith('/local/') ? window.location.origin + session.cover_url : session.cover_url;
      }
      
      return `
        <div style="display: flex; align-items: center; gap: 20px; height: 100%;">
          <div style="flex: 0 0 140px;">
            <img src="${coverUrl}" style="width: 140px; height: 140px; border-radius: 12px; object-fit: cover; box-shadow: 0 4px 20px rgba(0,0,0,0.4);" />
          </div>
            <div style="flex: 1; display: flex; flex-direction: column; height: 140px;">
              <div style="font-size: 1.3em; font-weight: 700; color: #fff; margin-bottom: 6px; line-height: 1.2;">${session.title}</div>
              <div style="font-size: 1em; color: #aaa; margin-bottom: 4px;">${session.author || ''}</div>
              <div style="
            white-space: nowrap;
            animation: marquee 15s linear infinite;
            padding-left: 100%;
            display: inline-block;
          ">
           ${session.series || ''}
          </div>
          <style>
            @keyframes marquee {
              0% { transform: translateX(0); }
              100% { transform: translateX(-100%); }
            }
          </style>
            <div style="margin-top: auto;">
              <!-- Listening percentage above the progress bar -->
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                <div style="font-size: 0.85em; font-weight: 600; color: #4a9eff;">${progress.toFixed(1)}%</div>
                <!-- Uncomment to show the word "progress" on the right:
                <div style="font-size: 0.75em; color: #666;">Progress</div>
                -->
              </div>
              <!-- Progress bar -->
              <div style="height: 6px; background: rgba(255,255,255,0.1); border-radius: 3px; margin: 0 0 6px 0;">
                <div style="height: 100%; width: ${progress}%; background: linear-gradient(90deg, #4a9eff 0%, #2979ff 100%); border-radius: 3px;"></div>
              </div>
              <!-- Time -->
              <div style="display: flex; justify-content: space-between; font-size: 0.85em; color: #ccc; font-family: monospace;">
                <span>${session.current_time_formatted || '00:00:00'}</span>
                <span>${session.total_duration_formatted || '00:00:00'}</span>
              </div>
            </div>
          </div>
        </div>
      `;
    }
    return '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #888; font-style: italic;">No active audiobooks</div>';
  ]]]
state:
  - operator: template
    value: |
      [[[ return entity.attributes.session_count > 0 ]]]
    styles:
      card:
        - opacity: "1"
  - operator: default
    styles:
      card:
        - opacity: "0.6"
```
</details>

#### Build the list of current sessions dynamically
![Example in UI](docs/hass-audiobookshelf-enhanced-UI-button-card-example2.png)


<details>
<summary>📝 Click to show the code</summary>

```yaml
type: custom:button-card
entity: sensor.audiobookshelf_current_sessions
show_label: true
show_name: false
show_state: false
show_icon: false
styles:
  card:
    - padding: 12px
    - background: >-
        linear-gradient(135deg, rgba(40,40,50,0.95) 0%, rgba(30,30,40,0.95)
        100%)
    - border-radius: 16px
    - box-shadow: 0 8px 32px rgba(0,0,0,0.3)
    - border: 1px solid rgba(255,255,255,0.1)
label: |
  [[[
    const sessions = entity.attributes.active_sessions || [];
    
    if (sessions.length === 0) {
      return '<div style="display: flex; align-items: center; justify-content: center; height: 100px; color: #888; font-style: italic;">No active audiobooks</div>';
    }
    
    let result = '';
    
    sessions.forEach((session, index) => {
      const progress = session.progress_percentage || 0;
      let coverUrl = '/local/icons/audiobook-default.png';
      if (session.cover_url) {
        coverUrl = session.cover_url.startsWith('/local/') ? window.location.origin + session.cover_url : session.cover_url;
      }
      
      result += `
        <div style="display: flex; align-items: center; gap: 16px; margin-bottom: ${index < sessions.length - 1 ? '16px' : '0'}; padding-bottom: ${index < sessions.length - 1 ? '16px' : '0'}; ${index < sessions.length - 1 ? 'border-bottom: 1px solid rgba(255,255,255,0.1)' : ''}">
          <div style="flex: 0 0 80px;">
            <img src="${coverUrl}" style="width: 80px; height: 80px; border-radius: 8px; object-fit: cover; box-shadow: 0 4px 12px rgba(0,0,0,0.3);" />
          </div>
          <div style="flex: 1; display: flex; flex-direction: column; min-height: 80px;">
            <div style="font-size: 1.1em; font-weight: 600; color: #fff; margin-bottom: 4px; line-height: 1.2;">${session.title}</div>
            <div style="font-size: 0.9em; color: #aaa; margin-bottom: 2px;">${session.author || ''}</div>
            <div style="font-size: 0.8em; color: #888; margin-bottom: 8px;">${session.series || ''}</div>
            <div style="margin-top: auto;">
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                <div style="font-size: 0.85em; font-weight: 600; color: #4a9eff;">${progress.toFixed(1)}%</div>
              </div>
              <div style="height: 4px; background: rgba(255,255,255,0.1); border-radius: 2px; margin: 0 0 4px 0;">
                <div style="height: 100%; width: ${progress}%; background: linear-gradient(90deg, #4a9eff 0%, #2979ff 100%); border-radius: 2px;"></div>
              </div>
              <div style="display: flex; justify-content: space-between; font-size: 0.8em; color: #ccc; font-family: monospace;">
                <span>${session.current_time_formatted || '00:00:00'}</span>
                <span>${session.total_duration_formatted || '00:00:00'}</span>
              </div>
            </div>
          </div>
        </div>
      `;
    });
    
    return result;
  ]]]
```
</details>

### Simple Swipe Card with Button Card
![Example in UI](docs/hass-audiobookshelf-enhanced-UI-simple-swap-card-example.gif)
> **Requires:** [![Button Card](https://img.shields.io/badge/HACS-Button_Card-41BDF5)](https://github.com/custom-cards/button-card)  
> **Requires:** [![Simple Swap Card](https://img.shields.io/badge/HACS-Simple_Swipe_Card-41BDF5)](https://github.com/nutteloost/simple-swipe-card/tree/main)  
> 
> Simple Swipe Card creates a swipeable card slider with progress indicators and autoplay.

This card cannot build its contents automatically from the number of sessions. Add the number of cards you need manually.

Duplicate the button-card inside simple-swipe-card and set the card's index in **session_index:**.


<details>
<summary>📝 Click to show the code</summary>

```yaml
type: custom:simple-swipe-card
title: Audiobooks
parameters:
  card_style:
    - padding: 0px
  indicator: bottom
  transition_time: 300
  wrap: true
cards:
  - type: custom:button-card
    variables:
      session_index: 0
    entity: sensor.audiobookshelf_current_sessions
    show_entity_picture: false
    show_name: false
    show_state: false
    show_label: true
    show_icon: false
    aspect_ratio: 2/1
    styles:
      card:
        - padding: 16px
        - background: >-
            linear-gradient(135deg, rgba(40,40,50,0.95) 0%, rgba(30,30,40,0.95)
            100%)
        - border-radius: 16px
        - box-shadow: 0 8px 32px rgba(0,0,0,0.3)
        - border: 1px solid rgba(255,255,255,0.1)
    label: |
      [[[
        const sessions = entity.attributes.active_sessions || [];
        const index = variables.session_index || 0;
        
        if (sessions.length > index) {
          const session = sessions[index];
          const progress = session.progress_percentage || 0;
          
          // Build the cover URL
          let coverUrl = '/local/icons/audiobook-default.png';
          if (session.cover_url) {
            coverUrl = session.cover_url.startsWith('/local/') ? window.location.origin + session.cover_url : session.cover_url;
          }
          
          return `
            <div style="display: flex; align-items: center; gap: 20px; height: 100%;">
              <div style="flex: 0 0 140px;">
                <img src="${coverUrl}" style="width: 140px; height: 140px; border-radius: 12px; object-fit: cover; box-shadow: 0 4px 20px rgba(0,0,0,0.4);" />
              </div>
              <div style="flex: 1; display: flex; flex-direction: column; height: 140px; min-width: 0;">
                <div style="font-size: 1.3em; font-weight: 700; color: #fff; margin-bottom: 6px; line-height: 1.2; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${session.title}</div>
                <div style="font-size: 1em; color: #aaa; margin-bottom: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${session.author || ''}</div>
                <div style="font-size: 0.8em; color: #888; margin-bottom: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${session.series || ''}</div>
                <div style="margin-top: auto;">
                  <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                    <div style="font-size: 0.85em; font-weight: 600; color: #4a9eff;">${progress.toFixed(1)}%</div>
                  </div>
                  <div style="height: 6px; background: rgba(255,255,255,0.1); border-radius: 3px; margin: 0 0 6px 0;">
                    <div style="height: 100%; width: ${progress}%; background: linear-gradient(90deg, #4a9eff 0%, #2979ff 100%); border-radius: 3px;"></div>
                  </div>
                  <div style="display: flex; justify-content: space-between; font-size: 0.85em; color: #ccc; font-family: monospace;">
                    <span style="flex-shrink: 0;">${session.current_time_formatted || '00:00:00'}</span>
                    <span style="flex-shrink: 0; margin-left: 8px;">${session.total_duration_formatted || '00:00:00'}</span>
                  </div>
                </div>
              </div>
            </div>
          `;
        }
        return '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #888; font-style: italic;">No active audiobooks</div>';
      ]]]
  - type: custom:button-card
    variables:
      session_index: 1
    entity: sensor.audiobookshelf_current_sessions
    show_entity_picture: false
    show_name: false
    show_state: false
    show_label: true
    show_icon: false
    aspect_ratio: 2/1
    styles:
      card:
        - padding: 16px
        - background: >-
            linear-gradient(135deg, rgba(40,40,50,0.95) 0%, rgba(30,30,40,0.95)
            100%)
        - border-radius: 16px
        - box-shadow: 0 8px 32px rgba(0,0,0,0.3)
        - border: 1px solid rgba(255,255,255,0.1)
    label: |
      [[[
        const sessions = entity.attributes.active_sessions || [];
        const index = variables.session_index || 0;
        
        if (sessions.length > index) {
          const session = sessions[index];
          const progress = session.progress_percentage || 0;
          
          // Build the cover URL
          let coverUrl = '/local/icons/audiobook-default.png';
          if (session.cover_url) {
            coverUrl = session.cover_url.startsWith('/local/') ? window.location.origin + session.cover_url : session.cover_url;
          }
          
          return `
            <div style="display: flex; align-items: center; gap: 20px; height: 100%;">
              <div style="flex: 0 0 140px;">
                <img src="${coverUrl}" style="width: 140px; height: 140px; border-radius: 12px; object-fit: cover; box-shadow: 0 4px 20px rgba(0,0,0,0.4);" />
              </div>
              <div style="flex: 1; display: flex; flex-direction: column; height: 140px; min-width: 0;">
                <div style="font-size: 1.3em; font-weight: 700; color: #fff; margin-bottom: 6px; line-height: 1.2; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${session.title}</div>
                <div style="font-size: 1em; color: #aaa; margin-bottom: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${session.author || ''}</div>
                <div style="font-size: 0.8em; color: #888; margin-bottom: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${session.series || ''}</div>
                <div style="margin-top: auto;">
                  <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                    <div style="font-size: 0.85em; font-weight: 600; color: #4a9eff;">${progress.toFixed(1)}%</div>
                  </div>
                  <div style="height: 6px; background: rgba(255,255,255,0.1); border-radius: 3px; margin: 0 0 6px 0;">
                    <div style="height: 100%; width: ${progress}%; background: linear-gradient(90deg, #4a9eff 0%, #2979ff 100%); border-radius: 3px;"></div>
                  </div>
                  <div style="display: flex; justify-content: space-between; font-size: 0.85em; color: #ccc; font-family: monospace;">
                    <span style="flex-shrink: 0;">${session.current_time_formatted || '00:00:00'}</span>
                    <span style="flex-shrink: 0; margin-left: 8px;">${session.total_duration_formatted || '00:00:00'}</span>
                  </div>
                </div>
              </div>
            </div>
          `;
        }
        return '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #888; font-style: italic;">No active audiobooks</div>';
      ]]]
```
</details>

![Example in UI](docs/hass-audiobookshelf-enhanced-UI-simple-swap-card-example2.gif)


<details>
<summary>📝 Click to show the code</summary>

```yaml
type: custom:simple-swipe-card
title: Audiobooks
parameters:
  card_style:
    - padding: 0px
  indicator: bottom
  transition_time: 300
  wrap: true
cards:
  - type: markdown
    content: >
      {% if states('sensor.audiobookshelf_current_sessions')|int > 0 and
      states.sensor.audiobookshelf_current_sessions.attributes.active_sessions
      %} {% set session =
      states.sensor.audiobookshelf_current_sessions.attributes.active_sessions[0]
      %} {% set progress = session.progress_percentage|float %}

      <div style="display: flex; align-items: center; gap: 20px; padding: 16px;
      background: linear-gradient(135deg, rgba(40,40,50,0.95) 0%,
      rgba(30,30,40,0.95) 100%); border-radius: 16px; border: 1px solid
      rgba(255,255,255,0.1); box-shadow: 0 8px 32px rgba(0,0,0,0.3);">
        <div>
          <img src="{{ session.cover_url }}"
               alt="Cover: {{ session.title }}"
               style="width: 140px; height: 140px; border-radius: 12px; object-fit: cover; box-shadow: 0 4px 20px rgba(0,0,0,0.4);">
        </div>
        <div style="flex: 1;">
          <div style="font-size: 1.3em; font-weight: bold; color: #fff; margin-bottom: 6px; line-height: 1.2;">
            📖 {{ session.title }}
          </div>
          <div style="font-size: 1em; color: #aaa; margin-bottom: 4px;">
            ✍️ {{ session.author }}
          </div>
      {% if session.series and session.series|trim %} <div style="font-size:
      0.9em; color: #888; margin-bottom: 12px;">
        📚 {{ session.series }}
      </div> {% endif %}
          <div style="margin-top: 20px;">
            <div style="font-size: 0.9em; font-weight: bold; color: #4a9eff; margin-bottom: 4px;">
              ⏳ {{ "%.1f"|format(progress) }}%
            </div>
            <div style="height: 6px; background: rgba(255,255,255,0.1); border-radius: 3px; overflow: hidden;">
              <div style="height: 100%; width: {{ progress }}%; background: linear-gradient(90deg, #4a9eff 0%, #2979ff 100%); border-radius: 3px;"></div>
            </div>
            <div style="display: flex; justify-content: space-between; font-family: monospace; font-size: 0.85em; color: #ccc; margin-top: 6px;">
              <span>▶️ {{ session.current_time_formatted }}</span>
              <span>⏱️ {{ session.total_duration_formatted }}</span>
            </div>
            <div style="display: flex; justify-content: space-between; font-size: 0.75em; color: #666; margin-top: 8px; padding-top: 8px; border-top: 1px solid rgba(255,255,255,0.1);">
              <span>🎙️ {{ session.narrator if session.narrator else 'Narrator not specified' }}</span>
              <span>👤 {{ session.username if session.username else 'User' }}</span>
            </div>
          </div>
        </div>
      </div> {% else %} <div style="padding: 20px; text-align: center; color:
      #888;">
        No active audiobooks
      </div> {% endif %}
  - type: markdown
    content: >
      {% if states('sensor.audiobookshelf_current_sessions')|int > 0 and
      states.sensor.audiobookshelf_current_sessions.attributes.active_sessions
      %} {% set session =
      states.sensor.audiobookshelf_current_sessions.attributes.active_sessions[1]
      %} {% set progress = session.progress_percentage|float %}

      <div style="display: flex; align-items: center; gap: 20px; padding: 16px;
      background: linear-gradient(135deg, rgba(40,40,50,0.95) 0%,
      rgba(30,30,40,0.95) 100%); border-radius: 16px; border: 1px solid
      rgba(255,255,255,0.1); box-shadow: 0 8px 32px rgba(0,0,0,0.3);">
        <div>
          <img src="{{ session.cover_url }}"
               alt="Cover: {{ session.title }}"
               style="width: 140px; height: 140px; border-radius: 12px; object-fit: cover; box-shadow: 0 4px 20px rgba(0,0,0,0.4);">
        </div>
        <div style="flex: 1;">
          <div style="font-size: 1.3em; font-weight: bold; color: #fff; margin-bottom: 6px; line-height: 1.2;">
            📖 {{ session.title }}
          </div>
          <div style="font-size: 1em; color: #aaa; margin-bottom: 4px;">
            ✍️ {{ session.author }}
          </div>
      {% if session.series and session.series|trim %} <div style="font-size:
      0.9em; color: #888; margin-bottom: 12px;">
        📚 {{ session.series }}
      </div> {% endif %}
          <div style="margin-top: 20px;">
            <div style="font-size: 0.9em; font-weight: bold; color: #4a9eff; margin-bottom: 4px;">
              ⏳ {{ "%.1f"|format(progress) }}%
            </div>
            <div style="height: 6px; background: rgba(255,255,255,0.1); border-radius: 3px; overflow: hidden;">
              <div style="height: 100%; width: {{ progress }}%; background: linear-gradient(90deg, #4a9eff 0%, #2979ff 100%); border-radius: 3px;"></div>
            </div>
            <div style="display: flex; justify-content: space-between; font-family: monospace; font-size: 0.85em; color: #ccc; margin-top: 6px;">
              <span>▶️ {{ session.current_time_formatted }}</span>
              <span>⏱️ {{ session.total_duration_formatted }}</span>
            </div>
            <div style="display: flex; justify-content: space-between; font-size: 0.75em; color: #666; margin-top: 8px; padding-top: 8px; border-top: 1px solid rgba(255,255,255,0.1);">
              <span>🎙️ {{ session.narrator if session.narrator else 'Narrator not specified' }}</span>
              <span>👤 {{ session.username if session.username else 'User' }}</span>
            </div>
          </div>
        </div>
      </div> {% else %} <div style="padding: 20px; text-align: center; color:
      #888;">
        No active audiobooks
      </div> {% endif %}

```
</details>

## Installation

### Installation with HACS

1. Make sure you have HACS fully set up (if you don't you can do so [here](https://hacs.xyz/docs/use/))
2. Add this repository as a custom repository (category Integration), then search for "Audiobookshelf Enhanced" and install it
3. Restart Home Assistant once it is installed
4. In the Home Assistant UI go to **Settings → Devices & Services → Add Integration** and select **Audiobookshelf Enhanced**
5. Proceed to [Configuration](#configuration)

HACS installs the integration into `custom_components/audiobookshelf-enhanced` (the manifest domain contains a hyphen). If you previously installed the old fork manually, remove the old `custom_components/audiobookshelf_enhanced` directory before restarting. Two directories with the same manifest domain make Home Assistant load the stale copy.

### Manual installation

1. Using the tool of choice open the directory (folder) for your Home Assistant configuration (where you find `configuration.yaml`)
2. If you do not have a `custom_components` directory (folder) there, you need to create it
3. Copy the `custom_components/audiobookshelf_enhanced` directory from this repository into `custom_components` and name the destination `audiobookshelf-enhanced` (the same path HACS uses)
4. Restart Home Assistant
5. In the Home Assistant UI go to **Settings → Devices & Services → Add Integration** and select **Audiobookshelf Enhanced**
6. Proceed to [Configuration](#configuration)

## Configuration

### Getting an API key

The integration reads server-wide user and session data, so the credential has to belong to an **admin** user.

1. Log in as an admin user
2. Go to Settings > API Keys
3. Create a new API key (give it a name and, optionally, an expiry)
4. Copy the key straight away - it is only shown once, when it is created

Use that key as the `API key` when setting up the integration.

**API Keys require Audiobookshelf v2.26.0 or newer.** On older servers you still have to use the legacy API token: go to Settings > Users, click on the admin account and copy the token from beneath the user's name. Legacy tokens are deprecated - from v2.26.0 Audiobookshelf labels that field "Legacy API Token" and warns that it will be removed in the future - so move to an API key once your server has been updated.

For more info on what the key can be used for see: https://api.audiobookshelf.org/#introduction

### Setting up via the UI
![Config in UI](docs/hass-audiobookshelf-enhanced-config.png)

| Variable        | Description                                                                                               |
| --------------- | --------------------------------------------------------------------------------------------------------- |
| `URL`           | The URL and port of your Audiobookshelf instance (must start with the protocol, http:// or https://)      |
| `API key`       | The API key that you got in the previous step                                                             |
| `Scan interval` | How regularly the data should be fetched from your Audiobookshelf instance (in seconds), defaults to 300s |

Only one Audiobookshelf server can be configured at a time.

To change the address or replace the API key later, use **Reconfigure** on the integration rather than removing and re-adding it - that keeps your sensors and their history. The update interval is under **Configure**, and takes effect without a restart.

## Credits

This project was generated from [@oncleben31](https://github.com/oncleben31)'s [Home Assistant Custom Component Cookiecutter](https://github.com/oncleben31/cookiecutter-homeassistant-custom-component) template.

Code template was mainly taken from [@Ludeeus](https://github.com/ludeeus)'s [integration_blueprint][integration_blueprint] template

---

[integration_blueprint]: https://github.com/custom-components/integration_blueprint
[black]: https://github.com/psf/black
[black-shield]: https://img.shields.io/badge/code%20style-black-000000.svg?style=for-the-badge
[buymecoffee]: https://www.buymeacoffee.com/wolffshots
[buymecoffeebadge]: https://img.shields.io/badge/buy%20me%20a%20coffee-donate-yellow.svg?style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/y/anryru/hass-audiobookshelf-enhanced.svg?style=for-the-badge
[commits]: https://github.com/anryru/hass-audiobookshelf-enhanced/commits/main
[license-shield]: https://img.shields.io/github/license/anryru/hass-audiobookshelf-enhanced.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-%40anryru-blue.svg?style=for-the-badge
[pre-commit]: https://github.com/pre-commit/pre-commit
[pre-commit-shield]: https://img.shields.io/badge/pre--commit-enabled-brightgreen?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/anryru/hass-audiobookshelf-enhanced.svg?style=for-the-badge
[releases]: https://github.com/anryru/hass-audiobookshelf-enhanced/releases
[user_profile]: https://github.com/anryru
