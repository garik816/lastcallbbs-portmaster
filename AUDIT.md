# Аудит Last Call BBS для RG353V

## Вихідні файли та v0.2.0

На RG353V через SSH перевірено розгорнуті `Last Call BBS.sh`, `lastcallbbs/install-gog.sh`, обидві розкладки та журнал v0.2.0. Окремий ZIP v0.2.0 і Git-репозиторій у перевірених каталогах не знайдено. Файли порту v0.3.0 зібрано в окремому локальному каталозі.

Зафіксовано, що v0.2.0 приймала попередження розпаковувача за достатню перевірку ZIP, не оновлювала `gogdata` після заміни інсталятора, вимагала ручного очищення часткової інсталяції, а маркер `.staged-v01` залишав застарілу робочу копію. Фільтр `System*.dll` вилучав `System.Speech.dll`. Відтворення на ARM64 дало `TypeLoadException` із посиланням на відсутню збірку. Робоча копія v0.3.0 зберігає `System.Speech.dll`, використовує основні збірки Mono з образу PortMaster та створюється заново під час запуску.

## Оригінальна Linux-версія GOG

Перевірений інсталятор `last_call_bbs_1_0_57778.sh` містить ZIP після заголовка MojoSetup. Python `zipfile` відкрив файли без запуску заголовка. Повна перевірка CRC повернула успіх. У каталозі `data/noarch/game/` фактично розпаковано 1979 файлів. SHA-256 інсталятора `0c3477bde295b55e338733a6e45a3e9c1ca9cdf300f3570b92d66995c52c7f8e`. [Офіційна сторінка GOG](https://www.gog.com/en/game/last_call_bbs).

`LastCallBBS.exe` є IL-only збіркою `Milwaukee` із метаданими CLR `v4.0.30319`. `AssemblyRef` містить `mscorlib`, `System.Core`, `System`, `System.Speech` версії 4.0 та `Ionic.Zip.Reduced` 1.9. Профіль CLR 4 не визначає точну версію вбудованого Mono, тому окремо перевірено PortMaster Mono 6.12.0.122. Оригінальний скрипт `LastCallBBS` вибирає між `LastCallBBS.bin.x86_64` і `LastCallBBS.bin.x86`. Обидва виконувані файли лишаються в інсталяції. Steam Linux depot 1511783 має схожу структуру, однак ця перевірка стосується GOG. [Список файлів Linux-депо](https://steamdb.info/depot/1511783/).

У збірці немає посилання на `FNA.dll` або `MonoGame.Framework`. Є прямі P/Invoke до SDL2, SDL2_image та Vorbis і керований рендерер OpenGL. fnaify окремо розпізнає `LastCallBBS.exe` у групі ігор без окремого фреймворку та створює `Desktop` у домашньому каталозі. Його DLL mappings містять OpenBSD-імена, тому порт використовує оригінальні мапінги GOG із Linux SONAME. Порти Axiom Verge, Celeste, Steel Assault і Timespinner підтверджують спосіб підключення Mono в PortMaster. Перевірка назв каталогів офіційного каталогу не виявила окремого порту Last Call BBS, Opus Magnum, SHENZHEN I/O, EXAPUNKS або MOLEK-SYNTEZ. [fnaify](https://github.com/rfht/fnaify/blob/013a3170f83f78aee4f0729cb81a2d1c9bd6878b/fnaify) · [PortMaster-New](https://github.com/PortsMaster/PortMaster-New/tree/main/ports) · [Посібник PortMaster для Mono/FNA](https://portmaster.games/contribute/porting/engines/fna/).

| P/Invoke | Linux-ціль | Фактичний результат на RG353V |
| --- | --- | --- |
| `SDL2.dll` | `libSDL2-2.0.so.0` | ARM64 SDL 2.32.10 завантажено із системи |
| `SDL2_image.dll` | `libSDL2_image-2.0.so.0` | Завантажено, символи `IMG_Init` і `IMG_Load` знайдено |
| `libvorbisfile.dll` | `libvorbisfile.so.3` | Завантажено, символи `ov_fopen`, `ov_read`, `ov_clear` знайдено |
| `SDL2_mixer.dll` | `libSDL2_mixer-2.0.so.0` | Наявний у конфігурації GOG; окремого `ModuleRef` для нього в грі немає |
| `Renderer_D3D11`, `kernel32.dll`, `user32.dll` | Гілки для Windows | Пробне завантаження D3D11 дає запис Mono; гра переходить до OpenGL |

GOG постачає також `libsteam_api.so` у каталогах x86. Перевірений запуск GOG створює профіль `NonSteamUser`. До пошуку бібліотек не додано каталоги `lib/` чи `lib64/` гри. Окремі ARM64-бібліотеки в ZIP не потрібні для перевіреної прошивки. На іншій прошивці `--diagnose` перевіряє SONAME і символи на пристрої.

Образ `mono-6.12.0.122-aarch64.squashfs` із PortMaster змонтовано лише для читання. Його розмір 262 057 984 байти. Вміст включає `mono` → `mono-sgen`, компілятор `mcs.exe`, `monodis`, стандартні керовані бібліотеки, Mono.Cecil 0.11.1 і 0.9.5. `mono --version` повернув 6.12.0.122 і `Architecture: arm64`. [Середовища виконання PortMaster](https://portmaster.games/installation/runtimes/).

## Графіка й прошивки

- На фізичній RG353V перевірено UnofficialOS 20260624, ядро 4.19.172, `rockchip-drm`, Mali GBM/EGL у `libmali.so.1.9.0` і SDL2 KMSDRM. Створено EGL-контекст OpenGL ES 3.2 з апаратним рендерером Mali-G52, GLSL ES 3.20 та поверхнею 640×480. Запит оригінального профілю OpenGL 3.3 на тому самому стеку завершився помилкою. GLX не доступний у цьому сеансі. Виявлений GL4ES 2.1 не надає профіль, який запитує гра.
- Оригінальний рендерер просить OpenGL 3.3 core і додає до шейдерів заголовки `#version 330 core` із блоками `std140`. Для GLES порт змінює профіль SDL на ES 3.2 і в копіях двох заголовків задає GLSL 320 ES та явну високу точність float/int. Виклики `glClearDepth`, `glDepthRange` та `glDrawBuffer` адаптовано до сигнатур GLES. `glGetTexImage` читає RGBA8 через тимчасовий framebuffer і відновлює попередній framebuffer читання. Діагностика в грі друкує API, GPU, версію GLSL і розмір поверхні.
- SDL2 відкривала аудіопристрій, але виклик мікшера з нативного аудіопотоку спричиняв падіння Mono. Порт викликає оригінальний мікшер з керованого потоку та передає PCM до черги SDL2. На цій версії UnofficialOS ініціалізація PulseAudio зависала, а ALSA відкрила відтворення через ALSA-плагін PipeWire. Вихід через `Environment.Exit` окремо відтворив падіння під час зупинки керованих потоків Mono. На шляху виходу після збереження профілю порт зупиняє чергу PCM і SDL2 та передає код гри в Linux `_exit`.
- На ArkOS і ROCKNIX результат слід перевіряти на конкретному образі та його драйвері. PortMaster повідомляє назву прошивки й розмір дисплея, а `--diagnose --graphics` вимірює доступний контекст. На ROCKNIX з Panfrost графіка йде через Mesa; збірки ROCKNIX для RK3566 також мали перемикання Mali/Panfrost. Профіль `LCBBS_GRAPHICS=desktop` залишає оригінальні шейдери. [ArkOS](https://github.com/christianhaitian/arkos) · [ROCKNIX](https://github.com/ROCKNIX/distribution) · [Mesa Panfrost](https://docs.mesa3d.org/drivers/panfrost.html).
- `mesa_pkg_0.1.squashfs` перевірено на консолі. Він має `swrast`/`kms_swrast`, а також компоненти VirGL, але не дав успішного старту оригінального профілю у спробі SDL `offscreen`. Box64 може запускати оригінальний x86-64 MonoKickstart як резерв на системі з достатнім OpenGL. Він додає трансляцію інструкцій і потребує сумісного графічного бекенду; вимірювань його швидкості на цій RG353V немає. [Box64](https://github.com/ptitSeb/box64) · [GL4ES](https://github.com/ptitSeb/gl4es).

## Перевірки

- **Автоматизовані.** На ARM64 Linux пройшли 9 тестів імпорту GOG. Сценарії охоплюють префікс shell, перевірку CRC, відновлення після переривання та пошкодження кешу, оновлення зі збереженням даних, кілька інсталяторів, ручний режим, відсутній файл і недопустимі шляхи. Синтаксис Bash та склад релізного ZIP перевірено на ПК. Пакет і метадані розпізнано штатним валідатором HarbourMaster.
- **На фізичній RG353V.** ZIP встановлено через HarbourMaster в режимі `--offline`. Сценарій `--check` перевірив і розпакував GOG у каталозі встановленого порту та завершився з кодом 0. Реліз запущено в новому мережевому просторі з єдиним інтерфейсом `lo`. На кадрі 950 зчитано ігровий робочий стіл на Mali-G52. Зображення має пропорції близько 16:9 у поверхні 640×480 і поля згори та знизу. SDL2 відкрила відтворення через ALSA. Подія `SDL_QUIT` на кадрі 1300 штатно завершила гру та launcher з кодом 0. Штатний gptokeyb2 розібрав усі прив’язки без попереджень. Прохід окремих головоломок, перевірка фізичними кнопками, звук із динаміка й ArkOS/ROCKNIX потребують окремого тесту.
- **Дані пристрою.** Перед оновленням скрипти, розкладки й журнал v0.2.0 скопійовано до `/storage/.cache/lastcallbbs-v020.2W002o`. HarbourMaster під час звичайного завантаження списку портів також мігрував старий формат метаданих кількох інших встановлених портів.
