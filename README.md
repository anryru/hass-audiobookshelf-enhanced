# Audiobookshelf Enhanced

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)

[![Black][black-shield]][black]

[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg?style=for-the-badge)](https://github.com/hacs/integration)
[![Project Maintenance][maintenance-shield]][user_profile]
[![GitHub Stars][stars-shield]][stars]

> ⚠️ **Важно:** Этот проект является форком [hass-audiobookshelf](https://github.com/wolffshots/hass-audiobookshelf) от wolffshots, значительно переработанным и расширенным.

## Этот компонент создает следующие общие сенсоры:

| Сущность            |       Тип       | Описание                                            |
| ------------------- | --------------- | --------------------------------------------------- |
| `open_sessions`     | `sensor`        | Показывает количество активных аудиосессий          |
| `recent_sessions`   | `sensor`        | Показывает количество недавно обновленных аудиосессий |
| `libraries`         | `sensor`        | Количество библиотек на сервере                     |
| `users`             | `sensor`        | Количество пользователей на сервере                 |
| `online_users`      | `sensor`        | Количество онлайн-пользователей на сервере          |

## А также добавляет следующие библиотечные сенсоры (для каждой найденной библиотеки):
| Сущность   | Тип       | Описание                                                   |
| ---------- | --------- | --------------------------------------------------------- |
| `items`    | `sensor`  | Количество элементов в библиотеке                         |
| `duration` | `sensor`  | Общее время воспроизводимого контента в библиотеке (часы) |
| `size`     | `sensor`  | Объем дискового пространства, занимаемого библиотекой (ГБ) |

## Примеры

![Пример сенсоров в устройстве](docs/hass-audiobookshelf-enhanced-example.png)

## Установка

### Установка через HACS

1. Убедитесь, что HACS полностью настроен (инструкция [здесь](https://hacs.xyz/docs/use/))
2. Откройте HACS в вашем экземпляре Home Assistant и найдите "Audiobookshelf Enhanced"
3. После установки перезапустите Home Assistant
4. В интерфейсе Home Assistant перейдите в "Настройки" -> "Интеграции", нажмите "+" и найдите "Audiobookshelf Enhanced"
5. Нажмите на "Audiobookshelf Enhanced" и перейдите к [Конфигурации](#конфигурация)

### Ручная установка

1. Откройте директорию конфигурации Home Assistant (где находится `configuration.yaml`)
2. Если у вас нет директории `custom_components`, создайте ее
3. Скачайте файл `AudiobookshelfEnhanced_vX.X.X.zip` из [последнего релиза](https://github.com/anryru/hass-audiobookshelf-enhanced/releases/latest)
4. Разархивируйте папку и поместите ее в `custom_components`
5. Перезапустите Home Assistant
6. В интерфейсе Home Assistant перейдите в "Настройки" -> "Интеграции", нажмите "+" и найдите "Audiobookshelf Enhanced"
7. Нажмите на "Audiobookshelf Enhanced" и перейдите к [Конфигурации](#конфигурация)

## Конфигурация

### Получение токена доступа

1. Войдите как администратор
2. Перейдите в Настройки > Пользователи
3. Нажмите на учетную запись
4. Скопируйте API токен из-под имени пользователя

Для получения дополнительной информации о том, как использовать токен, см.: https://api.audiobookshelf.org/#introduction

### Настройка через UI
![Конфигурация в UI](docs/hass-audiobookshelf-enhanced-config.png)

| Параметр             | Описание                                                                         |
| -------------------- | -------------------------------------------------------------------------------- |
| `URL`                | URL и порт вашего экземпляра Audiobookshelf (должен начинаться с протокола, http:// или https://) |
| `API key`            | API ключ, полученный на предыдущем шаге                                          |
| `Интервал сканирования` | Как часто данные должны запрашиваться с вашего экземпляра Audiobookshelf (в секундах), по умолчанию 300с |

## Особенности этой версии

Эта версия Audiobookshelf Enhanced включает:
- Улучшенную обработку активных сессий
- Поддержку дополнительных метаданных
- Оптимизацию производительности
- Расширенную документацию на русском языке

## Благодарности

Этот проект основан на [hass-audiobookshelf](https://github.com/wolffshots/hass-audiobookshelf) от [wolffshots](https://github.com/wolffshots).

Исходный проект был сгенерирован из шаблона [Home Assistant Custom Component Cookiecutter](https://github.com/oncleben31/cookiecutter-homeassistant-custom-component) от [@oncleben31](https://github.com/oncleben31).

Шаблон кода был взят из [integration_blueprint][integration_blueprint] от [@Ludeeus](https://github.com/ludeeus).

---

[integration_blueprint]: https://github.com/custom-components/integration_blueprint
[black]: https://github.com/psf/black
[black-shield]: https://img.shields.io/badge/code%20style-black-000000.svg?style=for-the-badge
[stars]: https://github.com/anryru/hass-audiobookshelf-enhanced/stargazers
[stars-shield]: https://img.shields.io/github/stars/anryru/hass-audiobookshelf-enhanced.svg?style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/y/anryru/hass-audiobookshelf-enhanced.svg?style=for-the-badge
[commits]: https://github.com/anryru/hass-audiobookshelf-enhanced/commits/main
[license-shield]: https://img.shields.io/github/license/anryru/hass-audiobookshelf-enhanced.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-%40anryru-blue.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/anryru/hass-audiobookshelf-enhanced.svg?style=for-the-badge
[releases]: https://github.com/anryru/hass-audiobookshelf-enhanced/releases
[user_profile]: https://github.com/anryru