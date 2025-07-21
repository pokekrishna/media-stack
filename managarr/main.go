package main

import (
	"fmt"
	"net/http"
)

func main() {
	http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, `
			<!DOCTYPE html>
			<html>
			<head><title>Home</title></head>
			<body>
				<h1>Welcome to Managarr</h1>
				<p><a href="/radarr">Radarr</a></p>
				<p><a href="/qbit">Qbittorrent</a></p>
				<p><a href="/prowlarr">Prowlarr</a></p>

			</body>
			</html>
		`)
	})

	http.HandleFunc("/radarr", func(w http.ResponseWriter, r *http.Request) {
		// http.Redirect(w, r, "http://media.local:7878", http.StatusFound)
		http.Redirect(w, r, "http://admin:admin@media.local:7878", http.StatusFound)
	})

	http.HandleFunc("/qbit", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Referrer-Policy", "no-referrer")
		http.Redirect(w, r, "http://media.local:5080", http.StatusMovedPermanently)
	})

	http.HandleFunc("/prowlarr", func(w http.ResponseWriter, r *http.Request) {
		http.Redirect(w, r, "http://admin:admin@media.local:9696", http.StatusFound)
	})

	http.ListenAndServe(":8080", nil)
}
