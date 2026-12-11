package parity

import (
	"slices"
	"testing"
)

func TestSelectImplementations(t *testing.T) {
	names := func(ims []impl) []string {
		var out []string
		for _, im := range ims {
			out = append(out, im.name)
		}
		return out
	}
	for _, tc := range []struct {
		list string
		want []string
	}{
		{"", []string{"Ruby", "Python"}},
		{"  ", []string{"Ruby", "Python"}},
		{"ruby", []string{"Ruby"}},
		{"Python", []string{"Python"}},
		{"python, ruby", []string{"Ruby", "Python"}},
	} {
		got, err := selectImplementations(tc.list)
		if err != nil {
			t.Fatalf("selectImplementations(%q): %v", tc.list, err)
		}
		if g := names(got); !slices.Equal(g, tc.want) {
			t.Errorf("selectImplementations(%q) = %v, want %v", tc.list, g, tc.want)
		}
	}
	for _, list := range []string{"rubyy", "ruby,", "ruby,go"} {
		if _, err := selectImplementations(list); err == nil {
			t.Errorf("selectImplementations(%q) succeeded, want an error", list)
		}
	}
}
