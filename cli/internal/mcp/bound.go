// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

package mcp

import (
	"bytes"
	"encoding/json"
	"fmt"
	"sort"
)

// The bound on one answer (Phase 44 batch 5, decision 8: F44-075).
//
// An answer whose serialized JSON is over the bound loses whole items from
// its lists, never part of one: the largest list gives way first, one item
// at a time from its end, until the answer fits. A list is one an object
// holds, at any depth through objects; a list inside a list's item is part
// of that item and is kept or left out with it. What was cut is said in the
// answer itself, in fixed fields and sentences written here:
//
//	"truncated": true,
//	"truncation": {"max_answer_bytes": …, "shown": {path: n}, "left_out": {path: n},
//	               "why": …, "narrow": …}
//
// An answer under the bound is the tool's, byte for byte.

// list is one list an answer's objects hold.
type list struct {
	path  string
	owner map[string]any
	key   string
	items []any
	sizes []int // each item's encoded length
	kept  int
}

func (l *list) size() int {
	total := 0
	for _, size := range l.sizes[:l.kept] {
		total += size + 1
	}
	return total
}

func encodeJSON(value any) ([]byte, error) {
	var out bytes.Buffer
	encoder := json.NewEncoder(&out)
	encoder.SetEscapeHTML(false)
	if err := encoder.Encode(value); err != nil {
		return nil, err
	}
	return bytes.TrimSpace(out.Bytes()), nil
}

// bounded cuts an encoded answer to maxBytes, whole items at a time.
func bounded(raw []byte, maxBytes int, narrow string) ([]byte, error) {
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.UseNumber()
	var answer any
	if err := decoder.Decode(&answer); err != nil {
		return nil, fmt.Errorf("bounding the result: %w", err)
	}
	top, isObject := answer.(map[string]any)
	if !isObject {
		top = map[string]any{"answer": answer}
	}
	var lists []*list
	collect(top, "", &lists)
	for _, each := range lists {
		each.sizes = make([]int, len(each.items))
		for index, item := range each.items {
			encoded, err := encodeJSON(item)
			if err != nil {
				return nil, fmt.Errorf("bounding the result: %w", err)
			}
			each.sizes[index] = len(encoded)
		}
		each.kept = len(each.items)
	}
	exhausted := false
	for {
		shown, leftOut := map[string]any{}, map[string]any{}
		for _, each := range lists {
			each.owner[each.key] = each.items[:each.kept]
			if each.kept < len(each.items) {
				shown[each.path] = each.kept
				leftOut[each.path] = len(each.items) - each.kept
			}
		}
		top["truncated"] = true
		top["truncation"] = map[string]any{
			"max_answer_bytes": maxBytes,
			"shown":            shown,
			"left_out":         leftOut,
			"why": fmt.Sprintf("The whole answer is over this server's bound of %d bytes, so whole items "+
				"were left out of the lists named in left_out, the largest list first, from its end. "+
				"No item shown was cut.", maxBytes),
			"narrow": narrowing(narrow),
		}
		out, err := encodeJSON(top)
		if err != nil {
			return nil, fmt.Errorf("bounding the result: %w", err)
		}
		over := len(out) - maxBytes
		if over <= 0 || exhausted {
			// Fits, or every list is empty: no item is ever cut, so an
			// answer whose fields alone are over the bound stays over it,
			// and says what it left out.
			return out, nil
		}
		for dropped := 0; dropped < over; {
			largest := largestList(lists)
			if largest == nil {
				exhausted = true
				break
			}
			largest.kept--
			dropped += largest.sizes[largest.kept] + 1
		}
	}
}

// collect finds the lists an object holds, through objects only, in the
// order of their paths, so the same answer is always cut the same way.
func collect(object map[string]any, prefix string, into *[]*list) {
	keys := make([]string, 0, len(object))
	for key := range object {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	for _, key := range keys {
		path := key
		if prefix != "" {
			path = prefix + "." + key
		}
		switch value := object[key].(type) {
		case []any:
			if len(value) > 0 {
				*into = append(*into, &list{path: path, owner: object, key: key, items: value})
			}
		case map[string]any:
			collect(value, path, into)
		}
	}
}

func largestList(lists []*list) *list {
	var largest *list
	for _, each := range lists {
		if each.kept > 0 && (largest == nil || each.size() > largest.size()) {
			largest = each
		}
	}
	return largest
}

func narrowing(narrow string) string {
	if narrow == "" {
		return "This tool takes no argument that narrows its answer. The bound is the server's: start culprit mcp " +
			"with a larger --max-answer-bytes to see more."
	}
	return narrow + ". Or start culprit mcp with a larger --max-answer-bytes."
}
