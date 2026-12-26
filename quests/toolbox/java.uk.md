# Квест: Java

[English](java.md) · [Русский](java.ru.md) · [Español](java.es.md) · [Deutsch](java.de.md) · [Français](java.fr.md) · Українська

[Усі інструменти](README.uk.md)

*Цей переклад зробив Claude, і жоден носій української мови його ще не читав. Якщо бачите
помилку, розкажіть нам в [обговореннях](https://github.com/freeunitorg/freeunit/discussions).*

Деякі з наших інструментів написано мовою Java. Найцікавіший із них TLA+: він бере маленьку модель
сервера й перебирає кожен порядок, у якому можуть відбуватися події. У цьому квесті ви встановите
Java і запустите програму з одного рядка.

## Можливо, вона у вас уже є

```sh
java -version
```

Потрібен номер від 11, наприклад `openjdk version "21.0.13"`. Стара Java каже `1.8`, це версія 8:
встановіть новішу. На Mac без Java команда є, але відповідає `Unable to locate a Java Runtime`.

## Встановлення

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install default-jdk-headless
```

**Fedora**

```sh
sudo dnf install java-latest-openjdk-devel
```

**macOS і Windows без WSL.** Відкрийте
[adoptium.net](https://adoptium.net/temurin/releases) і виберіть свою систему, версію 25 і *JDK*.
Для Mac із чипом M беріть *aarch64*, для Mac з Intel і більшості комп'ютерів із Windows беріть *x64*.
Завантажте файл `.pkg` для macOS або файл `.msi` для Windows, відкрийте його й залишайте
запропоновані відповіді. *Temurin* на тій сторінці є назвою цієї безкоштовної Java.

## Спробуйте

Відкрийте новий термінал. Створіть файл: наберіть `nano Hello.java`, а у Windows без WSL
`notepad Hello.java`. Вставте цей текст і збережіть його. У nano це Ctrl+O, Enter, Ctrl+X.

```java
class Hello { public static void main(String[] a) { System.out.println("Hello, I am running on Java " + Runtime.version().feature()); } }
```

Запустіть його в тому самому терміналі:

```sh
java Hello.java
```

**Готово, коли** програма відповідає своєю версією Java, 11 або новішою.

*Легше:* `java -version` показує номер від 11.
*Складніше:* навчити програму рахувати від 1 до 10.

## Якщо щось пішло не так

| Ви бачите | Що зробити |
|---|---|
| `command not found` або `is not recognized` | Відкрийте новий термінал. У Windows запустіть програму встановлення ще раз і перевірте, що *Add to PATH* увімкнено. |
| Досі стара версія | Дві Java живуть поруч. Ubuntu, Debian: `sudo update-alternatives --config java`. Windows, macOS: видаліть стару. |
| `error: file not found: Hello.java` | Ви в іншій теці, або редактор зберіг `Hello.java.txt`. |

*Кроки взято з: [adoptium.net](https://adoptium.net/installation/). Пакети для Linux беруться з
дистрибутивів.*
