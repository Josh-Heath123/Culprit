// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

package mcp

import (
	"context"
	"encoding/json"
	"fmt"
	"reflect"
	"strings"
	"testing"
)

// Each answer is bounded (Phase 44 batch 5, decision 8: F44-075). Over the
// bound it carries whole items only, says it was truncated, how many were
// shown and left out, and how to narrow the request.

func items(n int) []any {
	out := make([]any, n)
	for index := range out {
		out[index] = map[string]any{"id": fmt.Sprintf("item-%03d", index), "detail": strings.Repeat("x", 40)}
	}
	return out
}

func encoded(t *testing.T, value any) []byte {
	t.Helper()
	raw, err := json.Marshal(value)
	if err != nil {
		t.Fatal(err)
	}
	return raw
}

// structured returns both copies of an encoded answer, and fails unless
// they are the same answer.
func structured(t *testing.T, result map[string]any) (map[string]any, []byte) {
	t.Helper()
	raw := []byte(result["structuredContent"].(json.RawMessage))
	text := result["content"].([]map[string]any)[0]["text"].(string)
	if text != string(raw) {
		t.Fatalf("the two copies differ:\ntext:       %s\nstructured: %s", text, raw)
	}
	var answer map[string]any
	if err := json.Unmarshal(raw, &answer); err != nil {
		t.Fatal(err)
	}
	return answer, raw
}

func TestAnAnswerAtTheBoundIsWhole(t *testing.T) {
	answer := map[string]any{"kind": "list", "items": items(20)}
	size := len(encoded(t, answer))
	result, err := Encode(Result{Structured: answer}, size, "ask for less")
	if err != nil {
		t.Fatal(err)
	}
	got, raw := structured(t, result)
	if len(raw) != size || got["truncated"] != nil {
		t.Errorf("an answer of exactly the bound (%d bytes) changed: %d bytes, truncated=%v", size, len(raw), got["truncated"])
	}
}

func TestAnAnswerOneItemPastTheBoundLosesWholeItems(t *testing.T) {
	all := items(21)
	answer := map[string]any{"kind": "list", "items": all}
	bound := len(encoded(t, map[string]any{"kind": "list", "items": all[:20]}))
	result, err := Encode(Result{Structured: answer}, bound, "name fewer components")
	if err != nil {
		t.Fatal(err)
	}
	got, raw := structured(t, result)
	if len(raw) > bound {
		t.Errorf("the answer is %d bytes, over the bound of %d", len(raw), bound)
	}
	if got["truncated"] != true {
		t.Fatalf("an answer past the bound does not say it was truncated: %s", raw)
	}
	kept := got["items"].([]any)
	if len(kept) == 0 || len(kept) >= len(all) {
		t.Fatalf("kept %d of %d items", len(kept), len(all))
	}
	for index, item := range kept {
		if !reflect.DeepEqual(item, all[index]) {
			t.Errorf("item %d is not whole: %v", index, item)
		}
	}
	truncation, _ := got["truncation"].(map[string]any)
	shown, _ := truncation["shown"].(map[string]any)
	left, _ := truncation["left_out"].(map[string]any)
	if shown["items"] != float64(len(kept)) || left["items"] != float64(len(all)-len(kept)) {
		t.Errorf("shown %v and left out %v; kept %d of %d", shown, left, len(kept), len(all))
	}
	if narrow, _ := truncation["narrow"].(string); !strings.Contains(narrow, "name fewer components") {
		t.Errorf("the notice does not say how to narrow the request: %q", narrow)
	}
	if truncation["max_answer_bytes"] != float64(bound) {
		t.Errorf("the notice names the bound %v, not %d", truncation["max_answer_bytes"], bound)
	}
}

// The largest list loses items first, and a list inside an object is a list
// too; a list inside an item is part of that item, never cut.
func TestTheLargestListGivesWay(t *testing.T) {
	small := items(3)
	nested := []any{map[string]any{"id": "kept-whole", "parts": items(30)}}
	answer := map[string]any{"small": small, "walk": map[string]any{"readings": items(40)}, "nested": nested}
	bound := len(encoded(t, answer)) - 500
	result, err := Encode(Result{Structured: answer}, bound, "")
	if err != nil {
		t.Fatal(err)
	}
	got, raw := structured(t, result)
	if len(raw) > bound || got["truncated"] != true {
		t.Fatalf("%d bytes over a bound of %d: %s", len(raw), bound, raw)
	}
	if len(got["small"].([]any)) != 3 {
		t.Errorf("the small list lost items while a larger one had them")
	}
	// Whole or left out: the item is never cut inside.
	if kept := got["nested"].([]any); len(kept) != 0 && !reflect.DeepEqual(got["nested"], encodedThenDecoded(t, nested)) {
		t.Errorf("a list inside an item was cut: %v", kept)
	}
	left := got["truncation"].(map[string]any)["left_out"].(map[string]any)
	if left["walk.readings"] == nil {
		t.Errorf("left_out does not name walk.readings: %v", left)
	}
}

func encodedThenDecoded(t *testing.T, value any) any {
	t.Helper()
	var out any
	if err := json.Unmarshal(encoded(t, value), &out); err != nil {
		t.Fatal(err)
	}
	return out
}

// A tool with no argument that narrows it says so, and says how to raise
// the bound.
func TestAToolThatCannotNarrowSaysSo(t *testing.T) {
	answer := map[string]any{"items": items(50)}
	result, err := Encode(Result{Structured: answer}, 1000, "")
	if err != nil {
		t.Fatal(err)
	}
	got, _ := structured(t, result)
	narrow, _ := got["truncation"].(map[string]any)["narrow"].(string)
	if !strings.Contains(narrow, "no argument") || !strings.Contains(narrow, "--max-answer-bytes") {
		t.Errorf("the notice does not say the request cannot be narrowed: %q", narrow)
	}
}

// Through the server: its bound, and the tool's own way to narrow.
func TestTheServerBoundsEveryAnswer(t *testing.T) {
	server := &Server{
		Name: "culprit", Version: "test", MaxAnswerBytes: 2000,
		Tools: []Tool{{
			Name: "many", Description: "many items", Input: Schema{Properties: map[string]Property{}},
			Narrow: "ask for one thing",
			Handler: func(_ context.Context, _ map[string]any) Result {
				return Result{Structured: map[string]any{"items": items(100)}}
			},
		}},
	}
	responses := exchange(t, server,
		`{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}`,
		`{"jsonrpc":"2.0","method":"notifications/initialized"}`,
		`{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"many","arguments":{}}}`)
	result := responses[len(responses)-1]["result"].(map[string]any)
	text := result["content"].([]any)[0].(map[string]any)["text"].(string)
	structuredContent, _ := json.Marshal(result["structuredContent"])
	if len(text) > 2000 || !strings.Contains(text, `"truncated":true`) || !strings.Contains(text, "ask for one thing") {
		t.Errorf("the server's answer is %d bytes, over its bound of 2000, or carries no notice: %s", len(text), text)
	}
	var a, b any
	_ = json.Unmarshal([]byte(text), &a)
	_ = json.Unmarshal(structuredContent, &b)
	if !reflect.DeepEqual(a, b) {
		t.Errorf("the two copies differ")
	}
}

func TestTheDefaultBound(t *testing.T) {
	if DefaultMaxAnswerBytes != 40_000 {
		t.Errorf("the default bound is %d bytes, not the 40,000 ruled", DefaultMaxAnswerBytes)
	}
}

// When the fields outside every list are themselves over the bound, every
// list is emptied, and the answer says so: it is never returned uncut.
func TestAnAnswerWhoseFieldsAloneAreOverTheBoundEmptiesItsLists(t *testing.T) {
	answer := map[string]any{"header": strings.Repeat("h", 300), "items": items(5)}
	result, err := Encode(Result{Structured: answer}, 150, "")
	if err != nil {
		t.Fatal(err)
	}
	got, _ := structured(t, result)
	if kept := got["items"].([]any); len(kept) != 0 {
		t.Errorf("kept %d items of an answer whose fields alone are over the bound", len(kept))
	}
	left := got["truncation"].(map[string]any)["left_out"].(map[string]any)
	if left["items"] != float64(5) {
		t.Errorf("left_out says %v, not the 5 items left out", left)
	}
}

// Every bound from just above the smallest answer to past the whole one
// holds the answer at or under it, to the byte (F44-129). The tests above
// stop well short of the bound, so letting an answer through up to 200
// bytes over it passed them all. Items of uneven sizes, in lists of
// several sizes and depths, so a cut lands at every distance from the
// bound.
func TestEveryBoundIsHeldToTheByte(t *testing.T) {
	uneven := func(prefix string, n int) []any {
		out := make([]any, n)
		for index := range out {
			out[index] = map[string]any{"id": fmt.Sprintf("%s-%d", prefix, index), "detail": strings.Repeat("y", (index*37)%61)}
		}
		return out
	}
	answer := map[string]any{
		"kind":     "walk",
		"readings": uneven("reading", 23),
		"edges":    uneven("edge", 9),
		"walk":     map[string]any{"hops": uneven("hop", 14), "note": "a field outside every list"},
	}
	whole, err := encodeJSON(answer)
	if err != nil {
		t.Fatal(err)
	}
	bound := func(maxBytes int) []byte {
		t.Helper()
		result, err := Encode(Result{Structured: answer}, maxBytes, "ask for less")
		if err != nil {
			t.Fatal(err)
		}
		_, raw := structured(t, result)
		return raw
	}
	// The smallest answer: every list emptied, the notice naming each. Its
	// size moves by a few bytes with the bound's own digits.
	smallest := len(bound(1))
	from := smallest + len(fmt.Sprint(len(whole)))
	checked := 0
	for maxBytes := from; maxBytes <= len(whole)+50; maxBytes++ {
		raw := bound(maxBytes)
		if len(raw) > maxBytes {
			t.Fatalf("a bound of %d bytes let through an answer of %d (%d over)", maxBytes, len(raw), len(raw)-maxBytes)
		}
		if maxBytes >= len(whole) && string(raw) != string(whole) {
			t.Fatalf("an answer of %d bytes under a bound of %d was changed", len(whole), maxBytes)
		}
		checked++
	}
	if checked < 1000 {
		t.Fatalf("only %d bounds were checked, from %d to %d", checked, from, len(whole)+50)
	}
}
