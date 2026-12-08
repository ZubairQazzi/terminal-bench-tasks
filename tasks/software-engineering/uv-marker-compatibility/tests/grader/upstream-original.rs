mod marker { pub mod tree { pub mod test {

use uv_pep508::MarkerTree;

    fn m(s: &str) -> MarkerTree {
        s.parse().unwrap()
    }

    fn is_disjoint(left: impl AsRef<str>, right: impl AsRef<str>) -> bool {
        let (left, right) = (m(left.as_ref()), m(right.as_ref()));
        left.is_disjoint(right) && right.is_disjoint(left)
    }

#[test]

    fn isop_platform_exclusions() {
        let variables = [
            m("os_name == 'nt'"),
            m("sys_platform == 'linux'"),
            m("extra == 'a'"),
        ];
        let minterms: Vec<_> = (0..8)
            .map(|assignment| {
                variables
                    .iter()
                    .enumerate()
                    .fold(MarkerTree::TRUE, |clause, (index, variable)| {
                        clause.and(if assignment & (1 << index) == 0 {
                            variable.negate()
                        } else {
                            *variable
                        })
                    })
            })
            .collect();
        for truth_table in 1..255 {
            let marker = minterms
                .iter()
                .enumerate()
                .filter(|(index, _)| truth_table & (1 << index) != 0)
                .fold(MarkerTree::FALSE, |marker, (_, minterm)| {
                    marker.or(*minterm)
                });
            if let Some(rendered) = marker.try_to_string() {
                assert_eq!(m(&rendered), marker, "truth table {truth_table}");
            }
        }
    }

#[test]

    fn isop_version_range_bounds_roundtrip() {
        let marker = m(
            "(os_name == 'posix' and python_full_version <= '3.10') or (os_name != 'posix' and python_full_version >= '3.10')",
        );
        assert_eq!(
            m(&marker.try_to_string().expect("nontrivial marker")),
            marker
        );
        assert_eq!(
            m(&marker.negate().try_to_string().expect("nontrivial marker")),
            marker.negate()
        );
    }

#[test]

    fn test_combined_disjointness() {
        assert!(!is_disjoint(
            "os_name == 'a' and platform_version == '1'",
            "os_name == 'a'"
        ));
        assert!(!is_disjoint(
            "os_name == 'a' or platform_version == '1'",
            "os_name == 'a'"
        ));

        assert!(is_disjoint(
            "os_name == 'a' and platform_version == '1'",
            "os_name == 'a' and platform_version == '2'"
        ));
        assert!(is_disjoint(
            "os_name == 'a' and platform_version == '1'",
            "'2' == platform_version and os_name == 'a'"
        ));
        assert!(!is_disjoint(
            "os_name == 'a' or platform_version == '1'",
            "os_name == 'a' or platform_version == '2'"
        ));

        assert!(is_disjoint(
            "sys_platform == 'darwin' and implementation_name == 'pypy'",
            "sys_platform == 'bar' or implementation_name == 'foo'",
        ));
        assert!(is_disjoint(
            "sys_platform == 'bar' or implementation_name == 'foo'",
            "sys_platform == 'darwin' and implementation_name == 'pypy'",
        ));

        assert!(is_disjoint(
            "python_version >= '3.7' and implementation_name == 'pypy'",
            "python_version < '3.7'"
        ));
        assert!(is_disjoint(
            "implementation_name == 'pypy' and python_version >= '3.7'",
            "implementation_name != 'pypy'"
        ));
        assert!(is_disjoint(
            "implementation_name != 'pypy' and python_version >= '3.7'",
            "implementation_name == 'pypy'"
        ));
    }

} } }
