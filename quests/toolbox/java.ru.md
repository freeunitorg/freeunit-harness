# Квест: Java

[English](java.md) · Русский · [Español](java.es.md) · [Deutsch](java.de.md) · [Français](java.fr.md) · [Українська](java.uk.md)

[Все инструменты](README.ru.md)

Часть наших инструментов написана на Java. Самый интересный — TLA+: он берёт маленькую
модель сервера и перебирает все порядки, в которых могут идти события. В этом квесте вы
поставите Java и запустите программу из одной строки.

## Может быть, она уже есть

```sh
java -version
```

Нужно число 11 или больше, например `openjdk version "21.0.13"`. Старая Java пишет `1.8`,
это версия 8: поставьте новее. На Mac без Java такая команда есть, но отвечает
`Unable to locate a Java Runtime`.

## Поставить

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install default-jdk-headless
```

**Fedora**

```sh
sudo dnf install java-latest-openjdk-devel
```

**macOS и Windows без WSL.** Откройте
[adoptium.net](https://adoptium.net/temurin/releases) и выберите свою систему, версию 25 и
*JDK*. Для Mac с чипом M берите *aarch64*, для Mac с Intel и для большинства компьютеров с
Windows — *x64*. Скачайте файл `.pkg` для macOS или `.msi` для Windows, откройте его и соглашайтесь с
предложенными ответами. *Temurin* на той странице — название этой бесплатной Java.

## Попробовать

Откройте новый терминал. Создайте файл: наберите `nano Hello.java`, в Windows без WSL —
`notepad Hello.java`. Вставьте этот текст и сохраните. В nano это Ctrl+O, Enter, Ctrl+X.

```java
class Hello { public static void main(String[] a) { System.out.println("Hello, I am running on Java " + Runtime.version().feature()); } }
```

Запустите его в том же терминале:

```sh
java Hello.java
```

**Готово, когда** программа называет свою версию Java, 11 или больше.

*Легче:* `java -version` показывает число 11 или больше.
*Сложнее:* пусть программа сосчитает от 1 до 10.

## Если что-то пошло не так

| Вы видите | Что сделать |
|---|---|
| `command not found` или `is not recognized` | Откройте новый терминал. В Windows запустите установщик ещё раз и проверьте, что включено *Add to PATH*. |
| Всё ещё старая версия | Рядом живут две Java. Ubuntu, Debian: `sudo update-alternatives --config java`. Windows, macOS: удалите старую. |
| `error: file not found: Hello.java` | Вы в другой папке, или редактор сохранил `Hello.java.txt`. |

*Шаги взяты с [adoptium.net](https://adoptium.net/installation/). Пакеты для Linux — из самих
дистрибутивов.*
