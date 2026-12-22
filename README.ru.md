# Audiobookshelf Enhanced

[English](README.md) | Русский

Улучшенный форк [wolffshots/hass-audiobookshelf](https://github.com/wolffshots/hass-audiobookshelf). Домен интеграции остаётся `audiobookshelf-enhanced`, поэтому существующая установка Enhanced, её config entry, сущности и история сохраняются при обновлении поверх старой версии.

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)

[![pre-commit][pre-commit-shield]][pre-commit]
[![Black][black-shield]][black]

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge)](https://github.com/hacs/integration)
[![Project Maintenance][maintenance-shield]][user_profile]
[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

## Общие сенсоры

| Сущность | Тип | Описание |
| --- | --- | --- |
| `sensor.audiobookshelf_open_sessions` | `sensor` | Количество открытых аудиосессий |
| `sensor.audiobookshelf_recent_sessions` | `sensor` | Количество открытых сессий, обновлённых за последние две минуты |
| `sensor.audiobookshelf_libraries` | `sensor` | Количество библиотек на сервере |
| `sensor.audiobookshelf_users` | `sensor` | Количество пользователей на сервере |
| `sensor.audiobookshelf_users_online` | `sensor` | Количество пользователей онлайн |
| `sensor.audiobookshelf_auth_sessions` | `sensor` | Количество активных сессий аутентификации для настроенного пользователя (требуется Audiobookshelf v2.36.0+, иначе `unknown`) |
| `sensor.audiobookshelf_current_sessions` | `sensor` | Количество открытых сессий воспроизведения; полный список находится в атрибуте `active_sessions` |

## Сенсоры библиотек

Для каждой найденной библиотеки создаются:

| Сущность | Тип | Описание |
| --- | --- | --- |
| `sensor.audiobookshelf_<library>_items` | `sensor` | Количество элементов в библиотеке |
| `sensor.audiobookshelf_<library>_duration` | `sensor` | Общая длительность доступного контента (по умолчанию в часах) |
| `sensor.audiobookshelf_<library>_size` | `sensor` | Общий размер библиотеки на диске (по умолчанию в ГБ) |

`recent sessions` считает открытые сессии, которые сервер обновлял последние две минуты. Это максимально близкий к «сейчас играет» показатель, поскольку Audiobookshelf не сообщает, играет ли сессия или поставлена на паузу. Сенсор сравнивает время Home Assistant с метками времени сервера Audiobookshelf, поэтому при расхождении часов более чем на две минуты он может показывать ноль, даже когда пользователи слушают книги. Синхронизируйте оба сервера по NTP.

Новая библиотека получает свои сенсоры автоматически при следующем обновлении. После удаления библиотеки с сервера её сенсоры остаются в состоянии `unavailable`; при необходимости удалите их из реестра сущностей.

## Текущие сессии

`sensor.audiobookshelf_current_sessions` показывает количество открытых сессий воспроизведения, а сами сессии содержит в атрибуте `active_sessions`. Каждая запись включает имя пользователя, название книги, автора, чтеца, серию, `cover_url`, текущее и общее время, прогресс, устройство и `last_update`. Эти поля совпадают с исходным форком Enhanced, поэтому его шаблоны Lovelace можно использовать без изменений.

## Сенсоры авторов и серий

Для каждой книжной библиотеки создаётся по одному сенсору на автора и на серию, например `sensor.audiobookshelf_author_frank_herbert` и `sensor.audiobookshelf_series_dune`. Состояние — количество книг; атрибут `books` содержит название, автора, чтеца, серию, `cover_url`, `duration_minutes`, `progress_minutes` и `book_id`. У сенсоров авторов также есть `author_name`, у сенсоров серий — `series_name`. `progress_minutes` — прогресс прослушивания аккаунта, которому принадлежит API-ключ.

Сенсоры добавляются автоматически, когда появляется новый автор или серия. Если группа исчезает с сервера, её сущность становится `unavailable`, а не удаляется. Библиотеки подкастов пропускаются. API минимизированных элементов Audiobookshelf объединяет авторов и серии через запятую; имя, само содержащее запятую, невозможно отличить от нескольких имён.

## Кэш обложек

Атрибуты `cover_url` указывают на `/local/images/abs_covers/<hash>.<extension>`. Интеграция скачивает каждую обложку один раз в `<config>/www/images/abs_covers` и переиспользует файл при следующих опросах и после перезапусков; скачиваются только ещё отсутствующие обложки. Скачивание обложек выполняется в фоне, поэтому настройка интеграции и опросы не ждут загрузки изображений; при первом запуске файлы появляются по мере выполнения задачи. Имена файлов совпадают с исходным форком Enhanced, поэтому старый кэш переиспользуется. Обложки не удаляются автоматически. Удалите файл, чтобы заставить интеграцию скачать его заново, например после замены обложки с неизменившимся путём. `/local/...` отдаётся из папки `www` в каталоге конфигурации Home Assistant.

## Необязательные уведомления об обновлениях

Audiobookshelf не сообщает о доступных обновлениях через собственный API, поэтому эта функция **выключена по умолчанию**. Если включить **Check GitHub for new Audiobookshelf releases** в **Configure**, появится сущность `update.audiobookshelf_server`, которая раз в час сравнивает версию вашего сервера с последним опубликованным релизом.

Это единственное, что интеграция делает за пределами вашей локальной сети. Пока функция выключена, сущность обновления не создаётся и внешние запросы не выполняются.

## Действия

### `audiobookshelf-enhanced.remove_my_progress`

Удаляет прогресс прослушивания у всех книг, название серии которых совпадает с переданным текстом. **Отменить это нельзя.**

| Поле | Обязательно | Описание |
| --- | --- | --- |
| `series_name` | да | Сравнивается как подстрока с названием серии без учёта регистра. Не может быть пустым. |

Перед использованием стоит помнить:

- Прогресс удаляется у **аккаунта, которому принадлежит API-ключ**, а не у пользователя Home Assistant, вызвавшего действие. Название сервиса вводит в заблуждение.
- Сравнение идёт по подстроке, поэтому `Dune` также совпадёт с `Dune Chronicles`. Указывайте название серии максимально полно.

Действие обходит все элементы всех библиотек, поэтому на большом сервере может выполняться долго. Библиотеки подкастов не затрагиваются.

## Примеры

![Пример сенсоров устройства](docs/hass-audiobookshelf-enhanced-example.png)
![Пример сенсоров авторов и серий](docs/hass-audiobookshelf-enhanced-example2.png)

## Примеры карточек в Lovelace


### Пример использования со стандартными компонентами карточек
![Пример в UI](docs/hass-audiobookshelf-enhanced-UI-simple-example.png)


<details>
<summary>📝 Нажмите, чтобы увидеть код</summary>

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
                 alt="Обложка {{ session.title }}"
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
                <span>🎙️ {{ session.narrator if session.narrator else 'Чтец не указан' }}</span>
                <span>👤 {{ session.username if session.username else 'Пользователь' }}</span>
              </div>
            </div>
          </div>
        </div> {% else %} <div style="padding: 20px; text-align: center; color:
        #888;">
          Нет активных аудиокниг
        </div> {% endif %}

```
</details>


### Пример использования с Mushroom card
![Пример в UI](docs/hass-audiobookshelf-enhanced-UI-mushroom-example.png)

> **Требуется установка:** [![Mushroom](https://img.shields.io/badge/HACS-Mushroom-41BDF5)](https://github.com/piitaya/lovelace-mushroom)  
> Mushroom - набор красивых компонентов для карточек Home Assistant. Установите через HACS перед использованием этого примера.

<details>
<summary>📝 Нажмите, чтобы увидеть код</summary>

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
                 alt="Обложка книги"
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


### Пример использования с Button card
![Пример в UI](docs/hass-audiobookshelf-enhanced-UI-button-card-example.png)

> **Требуется установка:** [![Button Card](https://img.shields.io/badge/HACS-Button_Card-41BDF5)](https://github.com/custom-cards/button-card)  
> Button card - мощная кастомная карточка для создания уникальных кнопок с полным контролем над стилем и поведением.


<details>
<summary>📝 Нажмите, чтобы увидеть код</summary>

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
      
      // Формируем URL обложки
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
              <!-- Процент прослушанного слева сверху от прогресс-бара -->
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                <div style="font-size: 0.85em; font-weight: 600; color: #4a9eff;">${progress.toFixed(1)}%</div>
                <!-- Если хотите текст "прогресс" справа, раскомментируйте:
                <div style="font-size: 0.75em; color: #666;">Прогресс</div>
                -->
              </div>
              <!-- Прогресс-бар -->
              <div style="height: 6px; background: rgba(255,255,255,0.1); border-radius: 3px; margin: 0 0 6px 0;">
                <div style="height: 100%; width: ${progress}%; background: linear-gradient(90deg, #4a9eff 0%, #2979ff 100%); border-radius: 3px;"></div>
              </div>
              <!-- Время -->
              <div style="display: flex; justify-content: space-between; font-size: 0.85em; color: #ccc; font-family: monospace;">
                <span>${session.current_time_formatted || '00:00:00'}</span>
                <span>${session.total_duration_formatted || '00:00:00'}</span>
              </div>
            </div>
          </div>
        </div>
      `;
    }
    return '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #888; font-style: italic;">Нет активных аудиокниг</div>';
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

#### Если у вас имеются длинные названия, например название серии, то можно добавить бегущую строку
![Пример в UI](docs/hass-audiobookshelf-enhanced-UI-button-card-example.gif)

Пример редактирования

<details>
<summary>📝 Нажмите, чтобы увидеть код</summary>
замените:

```yaml
          <div style="flex: 1; display: flex; flex-direction: column; height: 140px;">
            <div style="font-size: 1.3em; font-weight: 700; color: #fff; margin-bottom: 6px; line-height: 1.2;">${session.title}</div>
            <div style="font-size: 1em; color: #aaa; margin-bottom: 4px;">${session.author || ''}</div>
            <div style="font-size: 0.8em; color: #888; margin-bottom: 12px;">${session.series || ''}</div>
```

на:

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

Полный пример карточки


<details>
<summary>📝 Нажмите, чтобы увидеть код</summary>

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
      
      // Формируем URL обложки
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
              <!-- Процент прослушанного слева сверху от прогресс-бара -->
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                <div style="font-size: 0.85em; font-weight: 600; color: #4a9eff;">${progress.toFixed(1)}%</div>
                <!-- Если хотите текст "прогресс" справа, раскомментируйте:
                <div style="font-size: 0.75em; color: #666;">Прогресс</div>
                -->
              </div>
              <!-- Прогресс-бар -->
              <div style="height: 6px; background: rgba(255,255,255,0.1); border-radius: 3px; margin: 0 0 6px 0;">
                <div style="height: 100%; width: ${progress}%; background: linear-gradient(90deg, #4a9eff 0%, #2979ff 100%); border-radius: 3px;"></div>
              </div>
              <!-- Время -->
              <div style="display: flex; justify-content: space-between; font-size: 0.85em; color: #ccc; font-family: monospace;">
                <span>${session.current_time_formatted || '00:00:00'}</span>
                <span>${session.total_duration_formatted || '00:00:00'}</span>
              </div>
            </div>
          </div>
        </div>
      `;
    }
    return '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #888; font-style: italic;">Нет активных аудиокниг</div>';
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

#### Есть возможность динамически формировать список из текущих сессий
![Пример в UI](docs/hass-audiobookshelf-enhanced-UI-button-card-example2.png)


<details>
<summary>📝 Нажмите, чтобы увидеть код</summary>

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
      return '<div style="display: flex; align-items: center; justify-content: center; height: 100px; color: #888; font-style: italic;">Нет активных аудиокниг</div>';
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


### Пример использования с Simple Swipe Card и Button Card
![Пример в UI](docs/hass-audiobookshelf-enhanced-UI-simple-swap-card-example.gif)
> **Требуется установка:** [![Button Card](https://img.shields.io/badge/HACS-Button_Card-41BDF5)](https://github.com/custom-cards/button-card)  
> **Требуется установка:** [![Simple Swap Card](https://img.shields.io/badge/HACS-Simple_Swipe_Card-41BDF5)](https://github.com/nutteloost/simple-swipe-card/tree/main)  
> 
> Simple Swipe Card - создает слайдер карточек со свайпом, индикацией прогресса и автопрокруткой.

В данной карточке нет возможности создавать наполнение автоматически основываясь на количестве сессий. Поэтому количество нужное вам нужно добавить в ручную.

Дублируете карточку button-card внутри simple-swipe-card
и у каждой указываете ее индекс в параметре **session_index:**


<details>
<summary>📝 Нажмите, чтобы увидеть код</summary>

```yaml
type: custom:simple-swipe-card
title: Аудиокниги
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
          
          // Формируем URL обложки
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
        return '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #888; font-style: italic;">Нет активных аудиокниг</div>';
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
          
          // Формируем URL обложки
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
        return '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #888; font-style: italic;">Нет активных аудиокниг</div>';
      ]]]
```
</details>

![Пример в UI](docs/hass-audiobookshelf-enhanced-UI-simple-swap-card-example2.gif)


<details>
<summary>📝 Нажмите, чтобы увидеть код</summary>

```yaml
type: custom:simple-swipe-card
title: Аудиокниги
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
               alt="Обложка {{ session.title }}"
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
              <span>🎙️ {{ session.narrator if session.narrator else 'Чтец не указан' }}</span>
              <span>👤 {{ session.username if session.username else 'Пользователь' }}</span>
            </div>
          </div>
        </div>
      </div> {% else %} <div style="padding: 20px; text-align: center; color:
      #888;">
        Нет активных аудиокниг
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
               alt="Обложка {{ session.title }}"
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
              <span>🎙️ {{ session.narrator if session.narrator else 'Чтец не указан' }}</span>
              <span>👤 {{ session.username if session.username else 'Пользователь' }}</span>
            </div>
          </div>
        </div>
      </div> {% else %} <div style="padding: 20px; text-align: center; color:
      #888;">
        Нет активных аудиокниг
      </div> {% endif %}

```
</details>
## Установка

### Установка через HACS

1. Убедитесь, что HACS полностью настроен (если нет, инструкция [здесь](https://hacs.xyz/docs/use/)).
2. Добавьте этот репозиторий как custom repository (категория Integration) и установите **Audiobookshelf Enhanced**.
3. Перезапустите Home Assistant.
4. В Home Assistant перейдите в Settings → Devices & Services → Add Integration и выберите **Audiobookshelf Enhanced**.
5. Перейдите к разделу [Конфигурация](#конфигурация).

HACS устанавливает интеграцию в `custom_components/audiobookshelf-enhanced` (домен из manifest содержит дефис). Если старый форк ставился вручную, удалите старую папку `custom_components/audiobookshelf_enhanced` перед перезапуском. Две папки с одинаковым доменом из manifest приводят к тому, что Home Assistant загружает устаревшую копию.

### Ручная установка

1. Откройте каталог конфигурации Home Assistant (где находится `configuration.yaml`).
2. Если папки `custom_components` нет, создайте её.
3. Скопируйте папку `custom_components/audiobookshelf_enhanced` из репозитория в `custom_components` и назовите её `audiobookshelf-enhanced` (тот же путь использует HACS).
4. Перезапустите Home Assistant.
5. В Home Assistant перейдите в Settings → Devices & Services → Add Integration и выберите **Audiobookshelf Enhanced**.
6. Перейдите к разделу [Конфигурация](#конфигурация).

## Конфигурация

### Получение API-ключа

Интеграция читает данные всех пользователей и сессий сервера, поэтому ключ должен принадлежать **администратору**.

1. Войдите как администратор.
2. Перейдите в Settings → API Keys.
3. Создайте новый API-ключ (укажите имя и при необходимости срок действия).
4. Сразу скопируйте ключ — он показывается только один раз, при создании.

Используйте этот ключ в поле `API key` при настройке интеграции.

**API-ключи требуют Audiobookshelf v2.26.0 или новее.** На более старых серверах придётся использовать legacy API token: Settings → Users → аккаунт администратора → скопировать токен под именем пользователя. Legacy-токены устарели — начиная с v2.26.0 Audiobookshelf подписывает это поле «Legacy API Token» и предупреждает о будущем удалении, — поэтому переходите на API-ключ после обновления сервера.

Подробнее: https://api.audiobookshelf.org/#introduction

### Настройка через UI

![Конфигурация в UI](docs/hass-audiobookshelf-enhanced-config.png)

| Поле | Описание |
| --- | --- |
| `URL` | URL и порт вашего экземпляра Audiobookshelf (должен начинаться с http:// или https://) |
| `API key` | API-ключ, полученный на предыдущем шаге |
| `Scan interval` | Интервал опроса сервера в секундах, по умолчанию 300 |

Одновременно можно настроить только один сервер Audiobookshelf.

Чтобы позже изменить адрес или заменить API-ключ, используйте **Reconfigure** у интеграции, а не удаляйте и не добавляйте её заново — так сохранятся сенсоры и их история. Интервал опроса меняется в **Configure** и применяется без перезапуска.

## Благодарности

Этот проект основан на [hass-audiobookshelf](https://github.com/wolffshots/hass-audiobookshelf) от [wolffshots](https://github.com/wolffshots).

Исходный проект был сгенерирован из шаблона [Home Assistant Custom Component Cookiecutter](https://github.com/oncleben31/cookiecutter-homeassistant-custom-component) от [@oncleben31](https://github.com/oncleben31).

Шаблон кода был взят из [integration_blueprint][integration_blueprint] от [@Ludeeus](https://github.com/ludeeus).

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
