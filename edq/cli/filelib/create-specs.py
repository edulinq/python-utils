# pylint: disable=invalid-name

"""
Create one or more FileSpecs.
"""

import argparse
import sys

import edq.core.argparser
import edq.filelib.spec
import edq.util.parse

def run_cli(args: argparse.Namespace) -> int:
    """ Run the CLI. """

    clobber = edq.util.parse.soft_boolean(args.clobber)

    specs = []
    for raw_spec in args.specs:
        specs.append(edq.filelib.spec.FileSpec.parse(raw_spec))

    for spec in specs:
        spec.create(args.base_dir, args.dest_dir, containment_dir = args.containment_dir, clobber = clobber)

    print(f"Created {len(specs)} FileSpecs.")

    return 0

def main() -> int:
    """ Get a parser, parse the args, and call run. """

    return run_cli(_get_parser().parse_args())

def _get_parser() -> argparse.ArgumentParser:
    """ Get a parser and add addition flags. """

    parser = edq.core.argparser.get_default_parser(__doc__.strip())

    parser.add_argument('specs', metavar = 'FILE_SPEC',
        type = str, nargs = '+',
        help = 'FileSpec to create. These specs will be parsed and can be provided as a JSON string or shorthand.')

    parser.add_argument('--base-dir', dest = 'base_dir',
        action = 'store', type = str, default = '.',
        help = 'The relative root for FileSpecs (default: %(default)s).')

    parser.add_argument('--dest-dir', dest = 'dest_dir',
        action = 'store', type = str, default = '.',
        help = 'The directory to create the FileSpecs within (default: %(default)s).')

    parser.add_argument('--containment-dir', dest = 'containment_dir',
        action = 'store', type = str, default = None,
        help = 'The directory that no created FileSpec can reference outside of, defaults to no value (containment will not be checked).')

    parser.add_argument('--clobber', dest = 'clobber',
        action = 'store', type = str, default = 'null', choices = ['true', 'false', 'null'],
        help = "The behavior for handling conflicting files ('true' = clobber, 'false' = no-clobber, 'infer' = infer mode (default: %(default)s).")

    return parser

if (__name__ == '__main__'):
    sys.exit(main())
