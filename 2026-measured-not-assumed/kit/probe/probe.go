// probe: open-loop HTTP client that sends requests at a constant rate and logs every request.
// Each request is scheduled on a fixed timetable (start + i/rate), independent of the
// latency of earlier requests, so slow or failing backends do not reduce the offered load.
// Output: CSV, one line per request:
//
//	seq,t_sched_ns,t_start_ns,lat_us,result,backend
//
// result is the HTTP status code (e.g. 200, 503) or an error class:
//
//	timeout, refused, reset, eof, unreach, other
//
// backend is the first line of the response body (agnhost /hostname returns the pod name).
package main

import (
	"bufio"
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"sync"
	"syscall"
	"time"
)

type rec struct {
	seq     int64
	sched   int64
	start   int64
	latUs   int64
	result  string
	backend string
}

func classify(err error) string {
	if err == nil {
		return "ok"
	}
	var ne net.Error
	if errors.As(err, &ne) && ne.Timeout() {
		return "timeout"
	}
	if errors.Is(err, context.DeadlineExceeded) {
		return "timeout"
	}
	s := err.Error()
	switch {
	case strings.Contains(s, "connection refused"):
		return "refused"
	case strings.Contains(s, "connection reset"):
		return "reset"
	case strings.Contains(s, "EOF"):
		return "eof"
	case strings.Contains(s, "no route to host"), strings.Contains(s, "network is unreachable"):
		return "unreach"
	}
	return "other"
}

func main() {
	url := flag.String("url", "", "target URL, e.g. http://203.0.113.10:30080/hostname")
	rate := flag.Float64("rate", 50, "requests per second (open loop)")
	timeout := flag.Duration("timeout", time.Second, "per-request timeout (connect + response)")
	dur := flag.Duration("duration", 0, "stop after this long (0 = until SIGINT/SIGTERM)")
	out := flag.String("out", "-", "output CSV file (- = stdout)")
	keepalive := flag.Bool("keepalive", false, "reuse connections (default: new TCP connection per request)")
	maxInflight := flag.Int("max-inflight", 2000, "cap on concurrent requests; excess requests are logged as 'dropped'")
	flag.Parse()
	if *url == "" {
		fmt.Fprintln(os.Stderr, "missing -url")
		os.Exit(2)
	}
	tr := &http.Transport{
		DisableKeepAlives:   !*keepalive,
		MaxIdleConnsPerHost: 64,
		DialContext:         (&net.Dialer{Timeout: *timeout}).DialContext,
	}
	cl := &http.Client{Transport: tr, Timeout: *timeout}

	var w io.Writer = os.Stdout
	if *out != "-" {
		f, err := os.Create(*out)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		defer f.Close()
		w = f
	}
	bw := bufio.NewWriterSize(w, 1<<16)
	fmt.Fprintln(bw, "seq,t_sched_ns,t_start_ns,lat_us,result,backend")
	recs := make(chan rec, 65536)
	var wwg sync.WaitGroup
	wwg.Add(1)
	go func() {
		defer wwg.Done()
		for r := range recs {
			fmt.Fprintf(bw, "%d,%d,%d,%d,%s,%s\n", r.seq, r.sched, r.start, r.latUs, r.result, r.backend)
		}
		bw.Flush()
	}()

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	sem := make(chan struct{}, *maxInflight)
	var wg sync.WaitGroup
	interval := time.Duration(float64(time.Second) / *rate)
	t0 := time.Now()
	var deadline time.Time
	if *dur > 0 {
		deadline = t0.Add(*dur)
	}
loop:
	for i := int64(0); ; i++ {
		next := t0.Add(time.Duration(i) * interval)
		if !deadline.IsZero() && next.After(deadline) {
			break
		}
		if d := time.Until(next); d > 0 {
			select {
			case <-stop:
				break loop
			case <-time.After(d):
			}
		} else {
			select {
			case <-stop:
				break loop
			default:
			}
		}
		select {
		case sem <- struct{}{}:
		default:
			recs <- rec{i, next.UnixNano(), time.Now().UnixNano(), 0, "dropped", ""}
			continue
		}
		wg.Add(1)
		go func(seq int64, sched time.Time) {
			defer wg.Done()
			defer func() { <-sem }()
			st := time.Now()
			resp, err := cl.Get(*url)
			r := rec{seq: seq, sched: sched.UnixNano(), start: st.UnixNano()}
			if err != nil {
				r.result = classify(err)
			} else {
				b, rerr := io.ReadAll(io.LimitReader(resp.Body, 256))
				resp.Body.Close()
				if rerr != nil {
					r.result = classify(rerr)
				} else {
					r.result = fmt.Sprint(resp.StatusCode)
					line := strings.SplitN(strings.TrimSpace(string(b)), "\n", 2)[0]
					r.backend = strings.Map(func(c rune) rune {
						if c == ',' || c < 32 {
							return '_'
						}
						return c
					}, line)
					if len(r.backend) > 63 {
						r.backend = r.backend[:63]
					}
				}
			}
			r.latUs = time.Since(st).Microseconds()
			recs <- r
		}(i, next)
	}
	wg.Wait()
	close(recs)
	wwg.Wait()
}
