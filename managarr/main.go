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
		host := r.Host
		target := fmt.Sprintf("http://admin:admin@%s:7878", host)
        http.Redirect(w, r, target, http.StatusFound)
	})

	http.HandleFunc("/qbit", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Referrer-Policy", "no-referrer")
		host := r.Host
		target := fmt.Sprintf("http://%s:5080", host)
		http.Redirect(w, r, target, http.StatusMovedPermanently)
	})

	http.HandleFunc("/prowlarr", func(w http.ResponseWriter, r *http.Request) {
		host := r.Host
		target := fmt.Sprintf("http://admin:admin@%s:9696", host)
		http.Redirect(w, r, target, http.StatusFound)
	})

	http.ListenAndServe(":8080", nil)
}
