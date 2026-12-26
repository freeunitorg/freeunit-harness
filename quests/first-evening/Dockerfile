# The first evening in one container: FreeUnit and the quests.
#
#   docker build -t freeunit-evening quests/first-evening
#   docker run -d --name evening -p 127.0.0.1:8080:8080 freeunit-evening
#   docker exec evening ./evening apply configs/broken-1.json

FROM ghcr.io/freeunitorg/freeunit:latest-minimal
ENV EVENING_INSIDE=1
WORKDIR /www
COPY evening ./
COPY configs ./configs
COPY page ./page
COPY configs/start.json /docker-entrypoint.d/start.json
EXPOSE 8080
