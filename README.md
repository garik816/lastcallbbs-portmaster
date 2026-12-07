> [!IMPORTANT]
> Development has moved to [RG353V-PortMaster](https://github.com/garik816/portmaster-rg353v-addons/tree/main/ports/lastcallbbs).
> This repository is retained for historical commits and existing releases. Use the unified repository for new development, issues and builds.

# Last Call BBS для PortMaster

Версія **0.3.0**. Порт використовує Linux-версію GOG, ARM64 Mono та SDL2 із прошивки. Після підготовки файлів підключення до мережі для запуску не потрібне.

## Встановлення

1. Візьміть `lastcallbbs.zip` із релізу. Покладіть його в `ports/autoinstall/` на карті й відкрийте PortMaster. На RG353V з UnofficialOS каталог портів доступний як `/roms/ports`. Для ручного встановлення розпакуйте ZIP безпосередньо в `ports/`, щоб поруч лежали `Last Call BBS.sh` і каталог `lastcallbbs/`.
2. Перевірте наявність `mono-6.12.0.122-aarch64.squashfs` у `PortMaster/libs/`. Якщо його немає, встановіть Mono через менеджер середовищ PortMaster або завантажте образ на ПК і скопіюйте його в `PortMaster/libs/`. [Середовища PortMaster](https://portmaster.games/installation/runtimes/) · [Образ Mono для ARM64](https://github.com/PortsMaster/PortMaster-Hosting/releases/download/large-files/mono-6.12.0.122-aarch64.squashfs).
3. Скопіюйте придбаний Linux-інсталятор GOG до `ports/lastcallbbs/` або `ports/lastcallbbs/installers/`. Використовуйте вихідне ім’я, наприклад `last_call_bbs_1_0_57778.sh`. Для ручного встановлення скопіюйте вміст каталогу Linux-гри безпосередньо в `ports/lastcallbbs/gamedata/`. Поруч із `LastCallBBS.exe` мають лежати `LastCallBBS.exe.config`, `Ionic.Zip.Reduced.dll`, `System.Speech.dll` та `Content/`.
4. Запустіть **Last Call BBS** у розділі **Ports**. Під час першого запуску скрипт перевіряє CRC файлів і показує перебіг розпакування у `log.txt`. Для нової версії GOG перемістіть старий `.sh` за межі каталогу порту та скопіюйте новий. Попередню інсталяцію збережено в `.gog/`. Налаштування і збереження знаходяться в `savedata/Last Call BBS/NonSteamUser/`.

## Перший тест на консолі

Перевірте завантаження ігрового робочого столу, читабельність тексту у вікнах, прокручування та перетягування з утриманням **A**. Відкрийте одну головоломку, вийдіть через меню гри і запустіть порт знову, щоб перевірити відновлення профілю. Перед тестом без мережі завчасно скопіюйте ZIP, Mono та інсталятор GOG.

| Кнопки | Дія |
| --- | --- |
| Лівий стік | Курсор |
| A / B | Ліва / права кнопка миші |
| X / Y | Enter / Space |
| L1 / L2 | Прокручування вгору / вниз із gptokeyb2 |
| R1 / R2 | Повільний курсор під час утримання / Tab |
| D-pad | Стрілки |
| Select | Escape |
| Start | Enter |
| Start + Select | Аварійне завершення через gptokeyb |

Для введення тексту можна під’єднати USB-клавіатуру. У режимі сумісності з gptokeyb першої версії інтерактивне введення вмикається через **Start + D-pad вниз**. [gptokeyb](https://github.com/PortsMaster/gptokeyb) · [gptokeyb2](https://github.com/PortsMaster/gptokeyb2).

## Діагностика через SSH

```bash
cd /roms/ports
bash './Last Call BBS.sh' --diagnose
bash './Last Call BBS.sh' --check
cat lastcallbbs/log.txt
```

`--check` розпаковує інсталятор за потреби, монтує Mono та готує керовану збірку. Для перевірки GPU запустіть `bash './Last Call BBS.sh' --diagnose --graphics --profile es`. Для ручного запуску без діалогу PortMaster та gptokeyb виконайте `bash './Last Call BBS.sh' --ssh`. Враховуйте, що інший процес може утримувати DRM. `LCBBS_GRAPHICS=desktop` вмикає оригінальний OpenGL 3.3 для драйвера, що надає цей профіль. На UnofficialOS порт вибирає ALSA, якщо SDL налаштована на PulseAudio. Для окремого тесту можна явно задати `LCBBS_AUDIO_DRIVER`. `MONO_LOG_LEVEL=debug MONO_LOG_MASK=dll` додає трасу завантаження бібліотек. `LCBBS_CAPTURE=/tmp/lcbbs.ppm` записує 240-й кадр, а `LCBBS_CAPTURE_FRAME` змінює його номер. `LCBBS_QUIT_AFTER_FRAME` надсилає грі подію завершення SDL після заданого кадру.

Після помилки запуску збережіть `lastcallbbs/log.txt` і, якщо він з’явився, файл `.zicrash` з підкаталогу `crash/` профілю. Новий запуск перезаписує `log.txt`.

## Збірка

```bash
python3 -m unittest discover -s tests -v
bash -n 'Last Call BBS.sh'
bash -n lastcallbbs/diagnose.bash
python3 tools/build_release.py
```

У `dist/` з’являються обидві назви ZIP і `SHA256SUMS`. В архів потрапляють лише явно перелічені файли проєкту. Для подання до каталогу PortMaster знадобиться окремий ігровий скриншот. Обкладинка в цьому пакеті створена для меню. [Вимоги до пакування PortMaster](https://portmaster.games/contribute/porting/packaging/).
