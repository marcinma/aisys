```sh
git clone https://github.com/microsoft/markitdown.git
docker compose run -v $(pwd):/data markitdown -c utf8 'file:///data/01-uruchamianie-kontenerow.pdf' -o /data/01-uruchamianie-kontenerow.md
```