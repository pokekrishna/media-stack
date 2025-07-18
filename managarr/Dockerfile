FROM golang:1.21-alpine

WORKDIR /app

# Copy main.go into the container
COPY ./main.go .

# Build the Go app
RUN go build -o main main.go

# Run the binary
CMD ["./main"]
